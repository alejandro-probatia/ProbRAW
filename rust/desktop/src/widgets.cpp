// Qt 6 Widgets adapter for src/probraw/ui/window/layout.py and control_panels.py.
// The model, image processing, history and export jobs belong to Rust.
#include "probraw-desktop/src/main.rs.h"
#include <QtWidgets/QtWidgets>
#include <QtNetwork/QtNetwork>
#include "layout.h"
#include "panels.h"
#include <memory>
#include <numeric>
#include <optional>
#include <array>
#include <cmath>
#include <stdexcept>

namespace probraw {
namespace {
QString text(rust::Str s) { return QString::fromUtf8(s.data(), qsizetype(s.size())); }
std::string bytes(const QString &s) { return s.toUtf8().toStdString(); }
void require(bool value, const char *msg) {
    if (!value) throw std::runtime_error(msg);
}

#include "preferences.h"
#include "update.h"
#include "gamut.h"
#include "samples.h"
#include "viewer_icons.h"

// Keep the original widgets (and tab order) when the splitter changes size.
class ViewerToolbar final : public QFrame {
    QVBoxLayout *rows=new QVBoxLayout(this);
    QHBoxLayout *first=new QHBoxLayout;
    QHBoxLayout *second=nullptr;
    QWidget *path=nullptr;
    QWidget *divider=nullptr;
    int reserved=0,gaps=0,wideWidth=0,previous=-2;
    static constexpr int pathMin=32;
    void arrange() {
        if(!path)return;
        const int spacing=viewer_bar_spacing(width(),reserved,gaps);
        // A long selectable path has a large Qt minimum size hint. Keep the
        // wide layout only if Qt can also honour the widest label (zoom).
        const bool compact=width()<wideWidth;
        if(previous==spacing && compact==(path->minimumWidth()!=0))return;
        previous=spacing;
        path->setMinimumWidth(compact?pathMin:0);
        if(spacing<0 && !second){
            second=new QHBoxLayout;
            second->setSpacing(3);
            rows->addLayout(second);
            divider->hide();
            const int split=first->indexOf(divider);
            while(first->count()>split)second->addItem(first->takeAt(split));
            second->setStretch(second->indexOf(path),1);
            first->addStretch(1);
        }else if(spacing>=0 && second){
            delete first->takeAt(first->count()-1);
            while(second->count())first->addItem(second->takeAt(0));
            delete second;
            second=nullptr;
            first->setStretch(first->indexOf(path),1);
            divider->show();
        }
        first->setSpacing(spacing<0?3:spacing);
        setFixedHeight(rows->sizeHint().height()+2*frameWidth());
    }
    void resizeEvent(QResizeEvent *event) override {
        QFrame::resizeEvent(event);
        arrange();
    }
public:
    ViewerToolbar() {
        setSizePolicy(QSizePolicy::Ignored,QSizePolicy::Fixed);
        rows->setContentsMargins(6,4,6,4);
        rows->setSpacing(3);
        rows->addLayout(first);
        first->setSpacing(3);
    }
    QHBoxLayout *line(){return first;}
    void finish(QWidget *name,QWidget *zoom,QWidget *split){
        ensurePolished();
        path=name;
        divider=split;
        gaps=first->count()-1;
        const auto m=rows->contentsMargins();
        reserved=2*frameWidth()+m.left()+m.right()+pathMin;
        for(int i=0;i<first->count();++i){
            auto *item=first->itemAt(i);
            if(item->widget()!=path)reserved+=item->minimumSize().width();
        }
        wideWidth=reserved+3*gaps+std::max(0,zoom->minimumWidth()-pathMin);
        arrange();
    }
};

class Histogram final : public QWidget {
    std::array<uint32_t,768> bins{};
    double low=0, high=0;
public:
    bool witnesses=true;
    QLabel *shadows=ui::note("Sombras: --"), *lights=ui::note("Luces: --");
    Histogram() { setMinimumSize(180,130); setMaximumHeight(150); }
    QSize sizeHint() const override {return {340,150};}
    void clear() {
        bins.fill(0);
        low=high=0;
        shadows->setText("Sombras: --");
        lights->setText("Luces: --");
        for(auto *label:{shadows,lights})label->setStyleSheet("font-size:12px;color:#d4d4d4;");
        update();
    }
    quint64 pixelCount() const {
        return std::accumulate(bins.begin(),bins.begin()+256,quint64(0));
    }
    void setBins(const rust::Vec<uint32_t> &values) {
        require(values.size()==bins.size(), "Histograma incompleto");
        std::copy(values.begin(), values.end(), bins.begin());
        const double count=double(pixelCount());
        low=high=0;
        if(count>0) for(int base:{0,256,512}){
            low=std::max(low,(bins[base]+bins[base+1])/count);
            high=std::max(high,(bins[base+254]+bins[base+255])/count);
        }
        shadows->setText("Sombras: "+QString::number(low*100,'f',2)+"%");
        lights->setText("Luces: "+QString::number(high*100,'f',2)+"%");
        shadows->setStyleSheet(low>5e-4?"font-size:12px;color:#707070;":"font-size:12px;color:#a8a8a8;");
        lights->setStyleSheet(high>5e-4?"font-size:12px;color:#f87171;":"font-size:12px;color:#a8a8a8;");
        update();
    }
    void paintEvent(QPaintEvent *) override {
        QPainter p(this);
        p.setRenderHint(QPainter::Antialiasing);
        p.fillRect(rect(),QColor("#202020"));
        const auto plot=rect().adjusted(8,8,-8,-24);
        QLinearGradient gradient(plot.topLeft(),plot.bottomLeft());
        gradient.setColorAt(0,QColor("#303030"));
        gradient.setColorAt(1,QColor("#242424"));
        p.fillRect(plot,gradient);
        p.setPen(QColor("#4a4a4a"));
        for(int i=1;i<4;++i){
            double x=plot.left()+i*plot.width()/4.;
            p.drawLine(QPointF(x,plot.top()),QPointF(x,plot.bottom()));
        }
        for(int i=1;i<3;++i){
            double y=plot.top()+i*plot.height()/3.;
            p.drawLine(QPointF(plot.left(),y),QPointF(plot.right(),y));
        }
        const double peak=*std::max_element(bins.begin(),bins.end());
        QColor colors[]={{248,113,113,170},{134,239,172,150},{96,165,250,150}};
        for(int c=0;peak>0 && c<3;c++){
            QPainterPath fill,line;
            fill.moveTo(plot.bottomLeft());
            for(int i=0;i<256;++i) {
                QPointF point(plot.left()+i*plot.width()/255.,plot.bottom()-plot.height()*(bins[c*256+i]/peak));
                fill.lineTo(point);
                if(i) line.lineTo(point);else line.moveTo(point);
            }
            fill.lineTo(plot.bottomRight());
            p.fillPath(fill,colors[c]);
            colors[c].setAlpha(245);
            p.setPen(QPen(colors[c],1.15));
            p.drawPath(line);
        }
        p.setPen(QColor("#5c5c5c"));
        p.drawRect(plot);
        for(bool black:{true,false}){
            int x=black?3:width()-15;
            p.setPen(QColor("#181818"));
            p.setBrush(QColor(witnesses && (black?low:high)>5e-4 ? (black?"#bdbdbd":"#f87171"):"#3a3a3a"));
            p.drawPolygon(QPolygon({QPoint(x,15),QPoint(x+6,3),QPoint(x+12,15)}));
            p.setPen(QColor("#b3b3b3"));
            p.drawText(rect().adjusted(8,0,-8,-4),(black?Qt::AlignLeft:Qt::AlignRight)|Qt::AlignBottom,
                       QString(black?"S ":"L ")+QString::number((black?low:high)*100,'f',2)+"%");
        }
    }
};


// Keep the RGB888 buffer and use the exact destination rectangle, as
// ImagePanel does. Converting to a pixmap before the transform changes
// nearest-neighbour decisions at half-pixel boundaries.
class ImageSurface final : public QGraphicsItem {
public:
    QImage rgb,rotated;
    int cachedTurn=0;
    QRectF normalizedCrop;
    QRect pixelCrop;
    void setCrop(QRectF normalized,QRect pixels){
        if(normalizedCrop==normalized && pixelCrop==pixels)return;
        prepareGeometryChange();
        normalizedCrop=normalized;
        pixelCrop=pixels;
        rotated={};
        update();
    }
    QRectF boundingRect() const override {
        const auto all=rgb.rect();
        auto requested=pixelCrop;
        if(normalizedCrop.isValid() && !all.isEmpty()){
            const auto x=crop_axis(normalizedCrop.x(),normalizedCrop.width(),all.width());
            const auto y=crop_axis(normalizedCrop.y(),normalizedCrop.height(),all.height());
            requested=QRect(x.start,y.start,x.length,y.length);
        }
        const auto clipped=all.intersected(requested);
        return QRectF(clipped.isValid()?clipped:all);
    }
    void display(const QImage &next){
        if(rgb.size()!=next.size())prepareGeometryChange();
        rgb=next;
        rotated={};
        update();
    }
    void paint(QPainter *p,const QStyleOptionGraphicsItem *,QWidget *) override {
        const auto matrix=p->worldTransform();
        p->save();
        const auto device=p->deviceTransform();
        const auto physical=std::hypot(device.m11(),device.m12());
        p->setRenderHint(QPainter::SmoothPixmapTransform,physical<1. && !qFuzzyCompare(physical,1.));
        if(matrix.type()<=QTransform::TxScale && matrix.m11()>0){
            const auto target=matrix.mapRect(boundingRect());
            p->resetTransform();
            p->drawImage(target,rgb,boundingRect());
        }else if(qFuzzyIsNull(matrix.m11())||qFuzzyIsNull(matrix.m12())){
            // ImagePanel rotates first, then interpolates the fitted image.
            // Reversing the order changes the rounding on colour boundaries.
            const int turn=std::abs(matrix.m11())>std::abs(matrix.m12())?180:(matrix.m12()>0?90:270);
            if(rotated.isNull()||turn!=cachedTurn){
                const auto source=boundingRect().toRect();
                const auto data=source==rgb.rect()?rgb:rgb.copy(source);
                rotated=data.transformed(QTransform().rotate(turn),Qt::SmoothTransformation);
                cachedTurn=turn;
            }
            const auto target=matrix.mapRect(boundingRect());
            p->resetTransform();
            p->drawImage(target,rotated,QRectF(rotated.rect()));
        }else p->drawImage(boundingRect(),rgb,boundingRect());
        p->restore();
    }
};

class Viewer final : public QGraphicsView {
    QGraphicsScene canvas;
    ImageSurface *image = new ImageSurface;
    QGraphicsPathItem *overlay = canvas.addPath({}, QPen(QColor("#44ef81"),0));
    ImageSurface clippingLayer;
    bool clippingEnabled=true;
    double angle=0;
    QString caption="Resultado";
#include "viewport.inc"
    Viewer *partner=nullptr;
    bool comparing=false;
    void comparison(bool dual) {
        if(comparing!=dual)std::swap(offset,alternateOffset);
        comparing=dual;
        positionImage();
        setBackgroundBrush(QColor(dual?"#202020":"#2b2b2b"));
        viewport()->update();
    }
    bool marking=false;
    QPolygonF corners;
    std::function<void()> pointsChanged;
    int tool=0,radius=2,selectedMarker=-1;
    QJsonArray markers;
    QPointF hover{-1,-1};
    std::function<void(int)> toolChanged;
    QPointF dragStart,dragEnd;
    bool dragging=false;
    QRectF edgeBox;
    // Keep the unrounded image coordinates while dragging. The committed
    // rectangle is rounded independently in image space by the controller.
    void drawEdge(QPainter &p) const {
        const auto box=dragging && tool==15?QRectF(dragStart,dragEnd).normalized():edgeBox;
        if(!box.isValid())return;
        const auto corners=viewportTransform().map(QPolygonF({box.topLeft(),box.topRight(),
                                                             box.bottomRight(),box.bottomLeft()}));
        // ImagePanel uses antialiasing through the outer frame as well.
        p.setRenderHint(QPainter::Antialiasing);
        p.save();
        auto font=p.font();
        font.setPixelSize(13);
        p.setFont(font);
        p.setPen(QPen(QColor("#38bdf8"),2));
        p.setBrush(QColor(56,189,248,34));
        p.drawPolygon(corners);
        p.setBrush(Qt::NoBrush);
        p.drawText(corners.first()+QPointF(6,-6),"MTF");
        p.restore();
    }
    std::function<void(int,QPointF,QPointF)> selected;
    void arm(int id){
        if(id && id!=14)restoreSource();
        // A Lab measurement keeps the current keyboard focus (for example
        // the matrix selector or the filmstrip), as in the original panel.
        setFocusPolicy(!id||id==9?Qt::TabFocus:Qt::StrongFocus);
        tool=id;
        hover={-1,-1};
        if(toolChanged)toolChanged(id);
        dragging=false;
        if(tool)marking=false;
        idleCursor();
        viewport()->update();
    }
    void geometryState(const QJsonObject &geom){
        restoreSource();
        // A stored crop defines the visible image. Keep the scene in full
        // image coordinates so sampling and picking still refer to the RAW.
        const auto rotation=geom["rotation_degrees"].toDouble();
        const auto r=geom["crop_normalized"].toArray();
        const auto px=geom["crop_rect"].toArray();
        QRectF normalized;
        QRect pixels;
        if(r.size()==4)normalized=QRectF(r[0].toDouble(),r[1].toDouble(),r[2].toDouble(),r[3].toDouble());
        if(px.size()==4)pixels=QRect(px[0].toInt(),px[1].toInt(),px[2].toInt(),px[3].toInt());
        image->setCrop(normalized,pixels);
        clippingLayer.setCrop(normalized,pixels);
        synchronize(magnification,rotation,angle!=rotation,actualScale);
    }
    void keyPressEvent(QKeyEvent *e) override {
        if(e->key()==Qt::Key_Escape && tool){arm(0);e->accept();return;}
        QGraphicsView::keyPressEvent(e);
    }
    QPointF sourcePoint(const QMouseEvent *event) const {
        // Two neighbouring device pixels can share the same rounded Qt point.
        const auto inverse=viewportTransform().inverted();
        // X11 reports integer device positions in logical units. Undoing
        // that conversion can put an exact cell edge one ulp below n.
        // Snap numerical noise before flooring the cell or sizing a crop.
        const auto edge=[](double v){
            const auto nearest=std::round(v);
            return std::abs(v-nearest)<1e-9?nearest:v;
        };
        if(actualScale && (tool==9 || tool==14)){
            // The picker consumes integer sample indices. Map the centre of
            // the clicked device cell, even for rotated and cropped images.
            const auto ratio=viewport()->devicePixelRatioF();
            // QWidget rounds the viewport origin when painting into the
            // window backing store. Convert both positions on that same grid.
            const QPointF anchor=viewport()->mapTo(window(),QPoint());
            const auto device=(anchor+event->position())*ratio;
            const auto origin=anchor*ratio;
            const QPointF centre(std::floor(edge(device.x()))-std::round(origin.x())+.5,
                                 std::floor(edge(device.y()))-std::round(origin.y())+.5);
            const auto source=inverse.map(centre/ratio);
            return {std::floor(source.x()),std::floor(source.y())};
        }
        const auto point=inverse.map(event->position());
        return {edge(point.x()),edge(point.y())};
    }
    void mouseMoveEvent(QMouseEvent *e) override {
        if(tool==9){hover=sourcePoint(e);viewport()->update();}
        if(panning){
            const auto delta=e->position()-previousPosition;
            const auto distance=e->position()-pressPosition;
            previousPosition=e->position();
            if(layoutState.can_pan && (std::abs(distance.x())>3.||std::abs(distance.y())>3.)){
                dragMoved=true;
                offset+=delta;
                positionImage();
            }
            e->accept();
            return;
        }
        if(dragging){
            const auto pos=sourcePoint(e);
            if(tool!=15||image->boundingRect().contains(pos))dragEnd=pos;
            viewport()->update();e->accept();return;
        }
        QGraphicsView::mouseMoveEvent(e);
    }
    void mouseReleaseEvent(QMouseEvent *e) override {
        if(panning && e->button()==Qt::LeftButton){
            panning=false;
            idleCursor();
            if(dragMoved)notifyView();
            e->accept();
            return;
        }
        if(dragging && e->button()==Qt::LeftButton){
            auto end=sourcePoint(e);
            const auto bounds=image->boundingRect();
            end.setX(std::clamp(end.x(),bounds.left(),bounds.right()));
            end.setY(std::clamp(end.y(),bounds.top(),bounds.bottom()));
            int active=tool;
            if(active==15){
                if(!image->boundingRect().contains(sourcePoint(e)))end=dragEnd;
                auto box=QRectF(dragStart,end).normalized();
                if(box.width()<8. || box.height()<8.){
                    dragging=false;
                    edgeBox=box;
                    viewport()->update();e->accept();return;
                }
            }
            if(active==9||active==14){dragging=false;viewport()->update();}else arm(0);
            if(selected)selected(active,dragStart,end);
            e->accept();return;
        }
        QGraphicsView::mouseReleaseEvent(e);
    }

    void mousePressEvent(QMouseEvent *event) override {
        if(event->button()==Qt::LeftButton && !image->rgb.isNull() && (spacePan || (!tool&&!marking))){
            panning=true;
            dragMoved=false;
            previousPosition=pressPosition=event->position();
            idleCursor();
            event->accept();
            return;
        }
        if(tool){
            if(event->button()==Qt::RightButton){arm(0);event->accept();return;}
            if(event->button()==Qt::LeftButton){
                dragStart=dragEnd=sourcePoint(event);
                dragging=image->boundingRect().contains(dragStart);
                event->accept();return;
            }
        }
        if(marking && event->button()==Qt::LeftButton){
            const auto p=sourcePoint(event);
            if(image->boundingRect().contains(p)){
                if(corners.size()==4) corners.clear();
                corners<<p;
                if(pointsChanged)pointsChanged();
                viewport()->update();
            }
            event->accept();
            return;
        }
        QGraphicsView::mousePressEvent(event);
    }
    // Camera JPEGs are painted separately. The scene, before/after surfaces,
    // picker, measurements and PNG/TIFF export only see developed pixels.
    QImage provisional;
    void showProvisional(const QImage &image){
        if(image.isNull() && provisional.isNull())return;
        provisional=image;
        viewport()->update();
    }
    QLabel *scaleText=new QLabel("100%",this);
    Viewer() {
        image->setZValue(-1);canvas.addItem(image);
        setScene(&canvas);
        setFocusPolicy(Qt::TabFocus);
        setMouseTracking(true);
        setFrameStyle(QFrame::NoFrame);
        setBackgroundBrush(QColor("#2b2b2b"));
        setStyleSheet("QGraphicsView{border:1px solid #5a5a5a;font-size:13px;}");
        scaleText->hide();
        setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
        setVerticalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
        setTransformationAnchor(NoAnchor);
        setResizeAnchor(NoAnchor);
        setMinimumSize(120,150);
    }
    void paintEvent(QPaintEvent *e) override {
        if(!provisional.isNull()){
            QPainter p(viewport());
            p.fillRect(viewport()->rect(),backgroundBrush());
            p.setRenderHint(QPainter::SmoothPixmapTransform);
            QRect target(QPoint(),provisional.size().scaled(viewport()->size(),Qt::KeepAspectRatio));
            target.moveCenter(viewport()->rect().center());
            p.drawImage(target,provisional);
            return;
        }
        QGraphicsView::paintEvent(e);
        if(!image->rgb.isNull()){
            QPainter p(viewport());
            drawSamples(p,viewportTransform(),markers,selectedMarker);
            drawEdge(p);
            if(tool==9&&image->boundingRect().contains(hover))
                magnify(p,viewport()->rect(),image->rgb,hover,mapFromScene(hover),radius);
            if(!comparing){
                // Draw the outline on the outer device cells. A logical
                // border could obscure several columns at fractional DPI.
                const auto ratio=viewport()->devicePixelRatioF();
                const auto size=viewport()->size()*ratio;
                p.scale(1./ratio,1./ratio);
                p.setPen(QPen(QColor("#5c5c5c"),0));p.setBrush(Qt::NoBrush);
                p.drawRect(QRect(QPoint(),size).adjusted(0,0,-1,-1));
            }
        }
        if (image->rgb.isNull()) {
            QPainter p(viewport());
            p.setPen(QColor("#e6e6e6"));
            p.drawText(viewport()->rect(),Qt::AlignCenter,caption);
        }
    }
    void leaveEvent(QEvent *e)override{
        hover={-1,-1};viewport()->update();QGraphicsView::leaveEvent(e);
    }
    void showClipping(bool active) { clippingEnabled=active; viewport()->update(); }
    void updateClipping(const QImage &pixels) {
        clippingLayer.display({});
        if(pixels.isNull()) return;
        QImage clipping;
        for(int y=0;y<pixels.height();++y){
            auto p=pixels.constScanLine(y);
            for(int x=0;x<pixels.width();++x,p+=3) {
                auto peak=std::max({p[0],p[1],p[2]});
                if(peak>1 && peak<254) continue;
                if(clipping.isNull()){
                    clipping=QImage(pixels.size(),QImage::Format_Indexed8);
                    if(clipping.isNull()) return;
                    clipping.setColorTable({qRgba(0,0,0,0),qRgba(44,156,255,110),qRgba(255,68,68,120)});
                    clipping.fill(0);
                }
                clipping.scanLine(y)[x]=peak<=1?1:2;
            }
        }
        clippingLayer.display(clipping);
    }
    void drawForeground(QPainter *p,const QRectF &) override {
        // Use the photograph's exact rotation, subpixel origin and downsampling
        // for its indexed mask. A nearest-neighbour mask shifts saturated edges.
        if(clippingEnabled && !clippingLayer.rgb.isNull()) clippingLayer.paint(p,nullptr,nullptr);
        drawPixelGrid(p);
        if(dragging&&tool!=9&&tool!=15){
            p->setPen(QPen(QColor("#42e2ff"),2./scaleFactor()));
            if(tool==8)p->drawRect(QRectF(dragStart,dragEnd).normalized());
            else p->drawLine(dragStart,dragEnd);
        }
        if(marking){
            p->setPen(QPen(QColor("#21ecb0"),2./scaleFactor()));
            if(corners.size()==4)p->drawPolygon(corners);
            else p->drawPolyline(corners);
            for(const auto &point:corners)p->drawEllipse(point,5./scaleFactor(),5./scaleFactor());
        }
    }
    double scaleFactor() const {return std::hypot(transform().m11(),transform().m12());}
    void reset(bool keepView=false) {
        clippingLayer.display({});
        image->setCrop({},{});
        clippingLayer.setCrop({},{});
        angle=0;edgeBox={};arm(0);markers={};
        if(!keepView){
            actualScale=false;
            magnification=1.;
            offset=alternateOffset={};
        }
        panning=false;
        resetTransform();
        display({});
        scaleText->setText("100%");
    }
    QImage result() const {return image->rgb;}
    // Retain the native resolution only while a smaller preview is on screen.
    // The sample picker, crop and MTF coordinates all refer to the source.
    QImage sourceFrame,sourceClipping,previewColor;
    bool needsSource() const {
        return tool || marking || !markers.isEmpty() || !edgeBox.isEmpty() ||
            image->pixelCrop.isValid() || image->normalizedCrop.isValid();
    }
    void restoreSource(){
        if(sourceFrame.isNull())return;
        image->display(sourceFrame);
        clippingLayer.display(sourceClipping);
        sourceFrame=sourceClipping=previewColor={};
        positionImage();
        showDisplayScale();
    }
    void previewFrame(const QImage &screen,const QImage &srgb,QSize native){
        if(screen.size()!=native){
            if(needsSource())return;
            if(sourceFrame.isNull()){
                sourceFrame=image->rgb;
                sourceClipping=clippingLayer.rgb;
            }
            previewColor=srgb;
            image->display(screen);
            positionImage();
        }else display(screen);
        updateClipping(srgb);
    }
    void display(const QImage &rgb) {
        sourceFrame=sourceClipping=previewColor={};
        if(rgb.isNull()!=image->rgb.isNull())
            setStyleSheet(rgb.isNull()?"QGraphicsView{border:1px solid #5a5a5a;font-size:13px;}":"QGraphicsView{border:0;}");
        image->display(rgb);
        positionImage();
    }
    void grid(const rust::Vec<double> &points) {
        require(points.size()%8==0,"Geometría de carta inválida");
        QPainterPath line;
        for (size_t i=0;i<points.size();i+=8) {
            line.moveTo(points[i],points[i+1]);
            for (size_t j=2;j<8;j+=2) line.lineTo(points[i+j],points[i+j+1]);
            line.closeSubpath();
        }
        overlay->setPath(line);
    }
};

// QGroupBox does not wrap its title. Keep the full name in the accessible
// label and tooltip when the splitter only leaves room for the tab name.
class ExplorerBox final : public QGroupBox {
    const QString fullTitle=tr("Explorador de unidades y carpetas");
    void fitTitle(){
        // theme.qss places the title at 8 px, with 4 px padding on each side.
        const auto title=fontMetrics().horizontalAdvance(fullTitle)+24<=width()
            ? fullTitle : tr("Explorador");
        if(title!=this->title())setTitle(title);
    }
public:
    ExplorerBox(){
        setTitle(fullTitle);
        setAccessibleName(fullTitle);
        setToolTip(fullTitle);
    }
protected:
    void resizeEvent(QResizeEvent *event) override {
        QGroupBox::resizeEvent(event);
        fitTitle();
    }
    void changeEvent(QEvent *event) override {
        QGroupBox::changeEvent(event);
        if(event->type()==QEvent::FontChange || event->type()==QEvent::StyleChange)fitTitle();
    }
};

// The mount path may be wider than the whole sidebar. Keep the full
// string in the model and expose it to the tooltip and accessibility APIs.
class RootSelector final : public QComboBox {
public:
    RootSelector(){
        setSizePolicy(QSizePolicy::Expanding,QSizePolicy::Fixed);
        connect(this,&QComboBox::currentTextChanged,this,&QWidget::setToolTip);
    }
    QSize sizeHint() const override {
        const auto natural=QComboBox::sizeHint();
        // Reserve a visible path prefix, an ellipsis, the drop-down arrow
        // and the theme margins. Extra space belongs to the selector.
        return {qMin(natural.width(),fontMetrics().horizontalAdvance("W…")+32),natural.height()};
    }
    QSize minimumSizeHint() const override {return sizeHint();}
protected:
    void paintEvent(QPaintEvent *) override {
        QStyleOptionComboBox opt;
        initStyleOption(&opt);
        const auto box=style()->subControlRect(QStyle::CC_ComboBox,&opt,QStyle::SC_ComboBoxEditField,this);
        opt.currentText=fontMetrics().elidedText(opt.currentText,Qt::ElideMiddle,qMax(0,box.width()-4));
        QStylePainter painter(this);
        painter.drawComplexControl(QStyle::CC_ComboBox,opt);
        painter.drawControl(QStyle::CE_ComboBoxLabel,opt);
    }
};

// Preserve the path itself for navigation and copying. The sidebar should
// keep its normal line count even if one directory name has no break point.
class DirectoryLabel final : public QLabel {
public:
    DirectoryLabel() {
        setSizePolicy(QSizePolicy::Ignored,QSizePolicy::Preferred);
        setFocusPolicy(Qt::StrongFocus);
        setContextMenuPolicy(Qt::ActionsContextMenu);
        auto *copy=new QAction(tr("Copiar ruta"),this);
        addAction(copy);
        copy->setShortcut(QKeySequence::Copy);
        copy->setShortcutContext(Qt::WidgetShortcut);
        connect(copy,&QAction::triggered,this,[this]{
            if(!text().isEmpty())QApplication::clipboard()->setText(text());
        });
    }

    int heightForWidth(int width) const override {
        // A normal QLabel is measured by QWidgetItem at least at the width
        // of its longest word. Keep this line count while allowing the tree
        // to shrink horizontally and eliding what would otherwise be clipped.
        return QLabel::heightForWidth(qMax(width,minimumSizeHint().width()));
    }
    QStringList visibleLines() const {
        const auto area=contentsRect();
        const auto value=text();
        const auto metrics=fontMetrics();
        if(value.isEmpty() || area.isEmpty())return {};
        if(area.width()>=minimumSizeHint().width() && heightForWidth(width())<=height())return {};
        // Qt can round fractional advances differently when the broken lines
        // are reshaped for display. Leave one space to cover the rounding.
        const int available=qMax(1,area.width()-metrics.horizontalAdvance(' '));
        const auto count=qMax(1,area.height()/qMax(1,metrics.lineSpacing()));
        if(count==1)return {metrics.elidedText(value,Qt::ElideMiddle,available)};
        QTextLayout layout(value,font());
        QTextOption option;
        option.setWrapMode(QTextOption::WrapAnywhere);
        layout.setTextOption(option);
        QStringList lines;
        layout.beginLayout();
        int offset=0;
        for(int i=1;i<count;++i){
            auto line=layout.createLine();
            if(!line.isValid())break;
            line.setLineWidth(available);
            lines<<value.mid(line.textStart(),line.textLength());
            offset=line.textStart()+line.textLength();
        }
        layout.endLayout();
        if(offset<value.size())lines<<metrics.elidedText(value.mid(offset),Qt::ElideLeft,available);
        return lines;
    }
protected:
    void paintEvent(QPaintEvent *event) override {
        const auto lines=visibleLines();
        if(lines.isEmpty())QLabel::paintEvent(event);
        else{
            QFrame::paintEvent(event);
            QPainter painter(this);
            painter.setPen(palette().color(foregroundRole()));
            painter.drawText(contentsRect(),Qt::AlignLeft|Qt::AlignVCenter,lines.join('\n'));
        }
        if(hasFocus()){
            QStyleOptionFocusRect option;
            option.initFrom(this);
            QPainter painter(this);
            style()->drawPrimitive(QStyle::PE_FrameFocusRect,&option,&painter,this);
        }
    }
};

// Use the available space for identifying the photo. Keep the native path
// intact for assistive technology and copying, even at the narrowest split.
class ViewerFile final : public QLabel {
    QString full;
    QAction *copyPath=new QAction(tr("Copiar ruta"),this);
    QString caption() const {return full.isEmpty()?tr("Sin archivo seleccionado"):full;}
    void display(){
        const auto fm=fontMetrics();
        const int space=contentsRect().width();
        const auto fits=[&](const QString &s){return fm.horizontalAdvance(s)<=space;};
        QString shown=caption();
        if(full.isEmpty()){
            if(!fits(shown))shown=tr("Sin archivo");
            if(!fits(shown))shown=fm.elidedText(QStringLiteral("—"),Qt::ElideRight,space);
        }else if(!fits(full)){
            const QFileInfo info(full);
            const auto name=info.fileName();
            if(fits(name)){
                shown=fm.elidedText(full,Qt::ElideLeft,space);
                if(!shown.endsWith(name))shown=name;
            }else{
                // A small label containing only "…tiff" cannot distinguish
                // two frames. Prefer the end of the stem in that case.
                const auto stem=info.completeBaseName();
                const auto suffix=name.mid(stem.size());
                shown=fm.elidedText(name,Qt::ElideLeft,space);
                if(!stem.isEmpty() && shown.size()<suffix.size()+3)
                    shown=fm.elidedText(stem,Qt::ElideLeft,space);
            }
        }
        if(shown!=text())setText(shown);
    }
    void resizeEvent(QResizeEvent *event) override {
        QLabel::resizeEvent(event);
        display();
    }
    void changeEvent(QEvent *event) override {
        QLabel::changeEvent(event);
        if(event->type()==QEvent::FontChange)display();
    }
public:
    // The toolbar must negotiate space with the natural path width, not
    // with the previous elision. Otherwise buttons expand at its expense.
    QSize sizeHint() const override {
        auto hint=QLabel::sizeHint();
        if(caption()!=text())hint.setWidth(fontMetrics().horizontalAdvance(caption()));
        return hint;
    }
    QSize minimumSizeHint() const override {
        return caption()==text()?QLabel::minimumSizeHint():sizeHint();
    }
    ViewerFile(){
        setText(caption());
        setAccessibleName(caption());
        setTextFormat(Qt::PlainText);
        setTextInteractionFlags(Qt::TextSelectableByMouse);
        setFocusPolicy(Qt::ClickFocus);
        setContextMenuPolicy(Qt::ActionsContextMenu);
        copyPath->setShortcut(QKeySequence::Copy);
        copyPath->setShortcutContext(Qt::WidgetShortcut);
        copyPath->setEnabled(false);
        addAction(copyPath);
        connect(copyPath,&QAction::triggered,this,[this]{
            if(!full.isEmpty())QApplication::clipboard()->setText(full);
        });
    }
    void setPath(const QString &value){
        full=QDir::toNativeSeparators(value);
        setAccessibleName(caption());
        setToolTip(value);
        copyPath->setEnabled(!full.isEmpty());
        updateGeometry();
        setSelection(0,0);
        display();
    }
};

class Window final : public QMainWindow {
    Editor &editor;
    // QSettings tracks key ordering per instance on Windows. The reference
    // shares one instance from display migration through the close event.
    QSettings &windowSettings;
    bool loaded=false, exporting=false, updating=false, rendering=false;
    Viewer *viewer=new Viewer;
    Histogram *hist=new Histogram;
    QLabel *details=new QLabel("Sin archivo seleccionado");
    ViewerFile *selection=new ViewerFile;
    QLabel *notices=new QLabel;
    DirectoryLabel *folder=new DirectoryLabel;
    QLabel *recipe=new QLabel("Ajustes iniciales");
    QListWidget *files=new QListWidget;
    QDockWidget *inspector=new QDockWidget("Inspección",this);
    const bool testing;
    const QString demoRoot;
    ui::Progress progress;
    ui::SessionPage session;
    ui::QueuePage batch;
    QTableWidget *queue=batch.table;
    QTabWidget *tabs=new QTabWidget,*left=new QTabWidget,*right=new QTabWidget;
    QSplitter *split=new QSplitter(Qt::Horizontal),*vertical=new QSplitter(Qt::Vertical);
    QSplitter *pair=new QSplitter(Qt::Horizontal);
    QWidget *legend=new QWidget;
    ViewerToolbar *toolbar=new ViewerToolbar;
    QToolButton *focus=new QToolButton;
    QList<int> sideWidths;
    Viewer *before=new Viewer;
    bool originalPending=false,initialFrame=false;
    QImage colorimetric;
    QCheckBox *witness=new QCheckBox("Testigos clipping"), *overlay=new QCheckBox("Overlay imagen");
    QLineEdit *recipePath=new QLineEdit;
    QLineEdit *batchInput=new QLineEdit,*batchOutput=new QLineEdit;
    QPlainTextEdit *exportLog=new QPlainTextEdit;
    ui::ColorControls colors;
    ui::DetailControls detail;
    ui::RawControls decode;
    bool resettingRecipe=false;
    QJsonObject activeDirs;
    QJsonArray profiles;
    int statsGeneration=0;
    const QStringList rawFilters={"*.raw","*.cr2","*.cr3","*.nef","*.arw","*.dng","*.raf","*.rw2","*.orf","*.pef"};
    const QStringList rasterFilters={"*.tif","*.tiff","*.png","*.jpg","*.jpeg"};
    const QStringList imageFilters=rawFilters+rasterFilters;
    QComboBox *drives=new RootSelector;
    QTreeView *tree=new QTreeView;
    QFileSystemModel *fs=nullptr;
    QSlider *thumbSize=new QSlider(Qt::Horizontal);
    QPlainTextEdit *events=new QPlainTextEdit;
    QThreadPool thumbnails,previews;
    int generation=0;
    // Keep model access on the GUI thread. Workers only observe expiration.
    using TileIndex=std::shared_ptr<QPersistentModelIndex>;
    QHash<QString,TileIndex> stripTiles;
    QTimer stripDelay;
    bool lazyStrip=false;
    QComboBox *iccFiles=new QComboBox;
    QLabel *iccDecision=nullptr;
    bool switchingICC=false,linkedAdjustment=false;
    QRadioButton *standard=new QRadioButton("Perfil ICC RGB estandar");
    QComboBox *space=new QComboBox;
    QRadioButton *existing=new QRadioButton("Perfiles ICC de la sesion");
    QLabel *iccStatus=ui::note<ui::ProfileNote>(""),*iccAvailability=ui::note<ui::ProfileNote>(""),*iccInfo=ui::note<ui::ProfileNote>("");
    QLabel *iccFile=ui::note<ui::ProfileNote>("Imagen seleccionada: ninguna\nNo hay imagen activa para comprobar ICC.");
    QLineEdit *references=new QLineEdit;
    QString sessionRoot;

    QPlainTextEdit *report=new QPlainTextEdit;
    QLabel *summary=new QLabel;
    QLineEdit *search=new QLineEdit;
    QPushButton *metadata=nullptr, *previous=nullptr, *next=nullptr;
    int inspecting=-1;
    QString inspectedImage;
    QComboBox *curve=new QComboBox;
    QComboBox *chart=new QComboBox;
    QCheckBox *profiling=new QCheckBox("Modo perfilado");
    QCheckBox *linear=new QCheckBox("Salida lineal");
    QDoubleSpinBox *exposure=new QDoubleSpinBox;
    QDoubleSpinBox *gamma=new QDoubleSpinBox;
    QLineEdit *balance=new QLineEdit;
    QPushButton *applyBalance=nullptr;
    QPushButton *save=new QPushButton("Exportar TIFF de 16 bits");
    QToolButton *compare=new QToolButton;
    QTimer timer,autosave;
    QCheckBox *batchAdjust=new ui::FormCheck("Aplicar ajustes básicos","y de nitidez");
    bool applyRowAdjustments=true;
    QString batchCompression;
    int batchThreads=0;
    QList<int> batchRows;
    bool buildingICC=false,buildingCache=false;
    int batchRow=-1;
    QString batchDir;
    QJsonArray completed;
    bool cancelBatch=false, rowRunning=false;
    ProfileControls panelControls() const {
        return {projectChanges(),bytes(referencePath->text()),bytes(profileType->currentText()),profileSetup()};
    }
    void profileControls(ui::ProfileList &panel, const QString &kind){
        connect(panel.list,&QComboBox::currentIndexChanged,this,[this,&panel](int i){
            if(updating||i<0)return;
            // Projects predating manifests may have a label only.
            if(i>0&&panel.list->itemData(i,Qt::UserRole+1).toString().isEmpty()){
                panel.name->setText(panel.list->currentText());
                return;
            }
            panel.actions[1]->click();
        });
        for(int index=0;index<panel.actions.size();++index){
            auto *button=panel.actions[index];
            connect(button,&QPushButton::clicked,this,[this,&panel,kind,index]{
                attempt([&]{
                    if(index==0&&sessionRoot.isEmpty()){
                        session.create->click();
                        if(sessionRoot.isEmpty())return;
                    }
                    auto id=panel.list->currentData().toString();
                    if(index==2&&!panel.active.isEmpty())id=panel.active;
                    bool onScreen=false;
                    if(index==2&&id.isEmpty()){
                        QMessageBox::information(this,"Info","Guarda o selecciona primero un perfil.");
                        return;
                    }
                    auto label=index==0 ? panel.name->text().trimmed() : id;
                    if(index==0 && label.isEmpty()) label=panel.title;
                    rust::Vec<rust::String> paths;
                    if(index>=2){
                        if(index==4&&!editor.has_clipboard(bytes(kind))){
                            QMessageBox::information(this,"Info","Copia primero ese tipo de ajuste desde una miniatura.");
                            return;
                        }
                        auto add=[&](const QString &file){
                            QFileInfo info(file);
                            if(QDir::match(rawFilters,info.fileName())){
                                paths.push_back(bytes(info.absoluteFilePath()));
                                onScreen|=info.absoluteFilePath()==current;
                            }
                        };
                        const auto selected=files->selectedItems();
                        for(auto *item:selected)add(stripPath(item));
                        if(selected.isEmpty()&&!current.isEmpty())add(current);
                        if(paths.empty()){
                            QMessageBox::information(this,"Info",index==3?"Selecciona un RAW con ajustes guardados.":"Selecciona uno o mas RAW de destino.");
                            return;
                        }
                    }
                    const auto controls=panelControls();
                    auto result=text(editor.named_profile(bytes(kind),index,bytes(label),std::move(paths),controls));
                    if(index==0){
                        auto data=QJsonDocument::fromJson(result.toUtf8()).object();
                        auto state=QJsonDocument::fromJson(data["state"].toString().toUtf8()).object();
                        panel.populate(state["controls"].toObject()[kind+"_profiles"].toArray(),data["id"].toString());
                        result=panel.title+" guardado: "+label;
                    }else if(index==3){
                        if(result.isEmpty()){QMessageBox::information(this,"Info","La imagen no contiene ese tipo de ajuste.");return;}
                        result=panel.title+" copiado desde "+result;
                    }else{
                        if(index==1){
                            panel.showActive(id);
                            if(id.isEmpty())return;
                            result=panel.title+" aplicado: "+panel.list->currentText();
                            restorePhoto();
                            restore(editor.settings(),false);
                            statusBar()->showMessage(result,8000);
                            panelRefresh=loaded;
                            refresh(true);
                            return;
                        }
                        result=panel.title+(index==2?" aplicado a ":" pegado en ")+result+" imagen(es)";
                        if(onScreen){
                            logPreview("Mochila ProbRAW aplicada: "+QFileInfo(current).fileName()+".probraw.json");
                            const auto zoom=viewer->scaleText->text();
                            restorePhoto();
                            viewer->scaleText->setText(zoom);
                            restore(editor.settings(),false);
                        }
                        refreshMarkers();
                    }
                    statusBar()->showMessage(result,8000);
                });
            });
        }
    }

    #include "preferences.inc"
    #include "gamut.inc"
    #include "mtf_tools.inc"
    #include "catalogue.inc"
    #include "samples.inc"
    #include "edit_tools.inc"
    void setAdjustmentsEnabled(bool enabled){
        for(auto *b:{colors.reset,colors.sample,colors.editCurve,detail.reset})b->setEnabled(enabled);
        colors.advanced->setEnabled(enabled);
        colors.tonePanel.enabled(enabled);
        detail.precision->setEnabled(enabled);
        for(auto *sliders:{&colors.sliders,&detail.sliders})for(const auto &b:sliders->values){
            b.slider->setEnabled(enabled);
            b.slider->setToolTip(enabled?"Se aplica al visor y al TIFF de esta foto.":"Seleccione una fotografía.");
        }
        colors.light->setEnabled(enabled);
        colors.temperature->setReadOnly(!enabled);
        colors.tint->setReadOnly(!enabled);
        colors.temperature->setToolTip("Temperatura de color de la fotografía");
        colors.tint->setToolTip("Matiz de la fotografía");
    }
    bool detailMoved=false;
    bool fullDetailRequested=false,fullDetailLoaded=false;
    bool refiningSource=false,paintingSource=false;
    // The display grid changes on promotion. Hold pixel tools until the full
    // frame has been painted; do not reopen the sidecar or reset undo/zoom.
    bool refineSource(){
        if(!loaded || !editor.is_overview())return false;
        if(editor.decoding() || !pending.isEmpty() || editor.selecting())return true;
        editor.refine_source();
        ++previewGeneration;
        refiningSource=true;
        rendering=false;
        sampleDelay.stop();
        mtfTimer.stop();
        awaitImage(current,{},true);
        statusBar()->showMessage(tr("Cargando detalle 1:1..."));
        return true;
    }
    void sourcePainted(){
        if(!paintingSource)return;
        paintingSource=false;
        viewer->setEnabled(true);
        before->setEnabled(true);
    }
    QString detailLoadMessage;
    void fitViewer(){
        fullDetailRequested=false;
        viewer->resetZoom();
    }
    void actualPixels(){
        const bool reload=loaded && !fullDetailRequested && QDir::match(rawFilters,QFileInfo(current).fileName());
        fullDetailRequested=true;
        // A colour or detail preview can still be on the 560/720 px grid.
        // Set the zoom against the original grid before replacing that preview.
        viewer->restoreSource();
        viewer->realPixels();
        // Initial RAW refinement replaces the entire previous preview. Later
        // moves and cache hits work against the existing full source.
        if(refineSource())return;
        refreshView(reload && !fullDetailLoaded);
        if(reload){
            const auto name=QFileInfo(current).fileName();
            if(viewPending && !fullDetailLoaded){
                detailLoadMessage=tr("Cargando vista previa:")+" "+name;
                statusBar()->showMessage(detailLoadMessage,8000);
            }else if(fullDetailLoaded){
                statusBar()->showMessage(tr("Vista previa en caché:")+" "+name,8000);
            }
        }
    }
    QTimer detailDelay;
    bool requestViewportRegion(){
        if(editor.is_overview() || viewer->result().size()!=detail.image || initialFrame || originalPending)return false;
        // A patch cannot replace the histogram of a reduced preview. On the
        // first 1:1 request refresh both histograms from the complete image.
        if(fullDetailRequested && hist->pixelCount()!=quint64(detail.image.width())*detail.image.height())return false;
        const auto area=viewer->previewRegion();
        if(!area.isValid())return false;
        editor.request_region(area.x(),area.y(),area.width(),area.height());
        toneDelay.stop();
        previewingTone=false;
        colorFrame=ColorFrame::None;
        viewPending=rendering=true;
        progress.rendering(true);
        timer.start();
        return true;
    }
    void refreshDetail(bool dragging=false){
        if(editor.selecting())return;
        if(dragging)showPendingSamples();
        // A single key step or reset does not time an interactive drag.
        if(!dragging)lastManualEdit=progress.last->text();
        else lastManualEdit.clear();
        const bool fit=!viewer->needsSource()&&!viewer->showsPartialSource()&&
            !initialFrame&&!originalPending&&std::max(detail.image.width(),detail.image.height())>720;
        if(dragging&&requestViewportRegion()){
            detailDelay.stop();
            return;
        }
        if(dragging&&fit&&!fullDetailRequested){
            // Use the display proxy only while the whole image is in view.
            // At 1:1, the enlarged viewport still uses the original samples.
            detailDelay.stop();
            toneDelay.stop();
            previewingTone=false;
            editor.request_detail_preview();
            colorFrame=ColorFrame::Reduced;
            viewPending=rendering=true;
            progress.rendering(true);
            timer.start();
            return;
        }
        refresh();
        colorFrame=ColorFrame::Full;
    }
    void adjust(bool detailValue,const QString &key,double value,bool dragging=false){
        if(updating||(!loaded&&!editor.selecting())||editor.decoding())return;
        attempt([&]{
            if(detailValue){
                editor.edit_detail(bytes(key),int(value),dragging&&detailMoved,panelControls());
                detailMoved=dragging;
                detail.profiles.selectSaved({});
                autosave.start();
                refreshDetail(dragging);
            }else{
                editor.edit_slider(bytes(key),value,panelControls());
                autosave.start();
                refreshColor();
            }
        });
    }
    void restorePhoto(){
        const auto state=QJsonDocument::fromJson(text(editor.photo_state()).toUtf8()).object();
        const auto profile=state["space"].toString();
        linkedAdjustment=state["linked_adjustment"].toBool();
        QScopedValueRollback<bool> guard(updating,true);
        if(state["active_profiles"].isObject()){
            const auto active=state["active_profiles"].toObject();
            colors.profiles.selectSaved(active["color_contrast"].toString());
            detail.profiles.selectSaved(active["detail"].toString());
            decode.profiles.selectSaved(active["raw_export"].toString());
        }
        const int idx=space->findText(profile);
        bool custom=idx<0 && !profile.isEmpty();
        iccFiles->setCurrentIndex(custom?includeIcc(profile):0);
        if(!custom)space->setCurrentIndex(idx<0?2:idx);
        standard->setChecked(!custom);
        existing->setChecked(custom);
        cameraChoice();
        cameraInfo(state);
        setAdjustmentsEnabled(loaded||editor.selecting());
        const auto render=state["render"].toObject();
        colors.sliders.read(render);
        // The controls belong to the highlighted file immediately. The
        // old display still needs its own crop to compute the zoom label.
        if(!editor.selecting())viewer->geometryState(render["geometry"].toObject());
        colors.readWhite(render);
        colors.advanced->setChecked(render["tone_curve_enabled"].toBool());
        colors.tonePanel.read(render);
        detail.sliders.read(state["detail"].toObject());
        balance->setToolTip(text(editor.balance_hint()));
    }
#include "queue_run.inc"
#include "direct.inc"
    QString current,pending,pendingRecipe;

    QAction *undoAction=nullptr,*redoAction=nullptr,*cropAction=nullptr;
    QToolButton *cropButton=nullptr;
    void updateEditActions() {
        if(undoAction) undoAction->setEnabled(editor.can_undo(false));
        if(redoAction) redoAction->setEnabled(editor.can_undo(true));
    }
    // The status bar also carries transient hints and session navigation.
    // Only explicit processing events belong in both logs.
    void logPreview(const QString &message){
        if(events)events->appendPlainText(message);
        if(batch.log)batch.log->appendPlainText(message);
    }
    template<class F> void attempt(F action) {
        try { action(); }
        catch (const std::exception &e) {
            const QString message=QString::fromUtf8(e.what());
            statusBar()->showMessage(message);
            logPreview(message);
        }
        updateEditActions();
    }

    template<class F> QPushButton *button(const QString &name,F fn) {
        auto *b=ui::push(name);
        connect(b,&QPushButton::clicked,this,[this,fn]{ attempt(fn); });
        return b;
    }

    template<class F> QAction *menu(QMenu *group,const QString &name,QKeySequence key,F fn) {
        auto *action=group->addAction(name);
        if (!key.isEmpty()) action->setShortcut(key);
        action->setToolTip(name);
        action->setStatusTip(name);
        connect(action,&QAction::triggered,this,[this,fn]{ attempt(fn); });
        return action;
    }

    QString previousStatus,previousTime,editMessage,editTime,restoredZoom,previewError;

    void rememberZoom(){
        // Restore the scale label at the point where the controls, including
        // rotation, are applied to the previous (possibly reduced) frame.
        const auto geometry=visualSettings()["geometry"].toObject();
        restoredZoom=viewer->scaleAfterRotation(geometry["rotation_degrees"].toDouble());
    }
    bool restoringHistory=false,historySource=false;
    QTimer toneDelay;
    bool comparisonOnly=false,previewingTone=false;
    bool viewPending=false;
    enum class ColorFrame { None, Full, Interactive, Reduced };
    ColorFrame colorFrame=ColorFrame::None;
    void refreshColor(bool interactive=true){
        if(editor.selecting())return;
        // Undo invalidates the interactive source. Keep using the full frame
        // until the next load, including the scale used to restore controls.
        // Fit clears the explicit 1:1 request, but the full RAW is still
        // available. Do not downsample it when fitting at real size or above.
        const bool sourceReady=fullDetailLoaded || !QDir::match(rawFilters,QFileInfo(current).fileName());
        const bool realPixels=sourceReady && viewer->result().size()==detail.image && viewer->displayScale()>=.98;
        const bool fit=interactive && !fullDetailRequested && !realPixels && !historySource &&
            !viewer->needsSource() && !detail.precision->isChecked() && !viewer->showsPartialSource();
        refresh();
        colorFrame=fit?ColorFrame::Interactive:ColorFrame::Full;
    }
    void refreshView(bool refineRaw=false){
        if(!loaded || initialFrame || !pending.isEmpty() || viewer->result().isNull())return;
        if(rendering && !viewPending)return;
        if(editor.is_overview()){
            if(refineRaw || fullDetailRequested || viewer->needsSource() || viewer->displayScale()>=.98 ||
               detail.precision->isChecked() || compare->isChecked())refineSource();
            else if(!viewer->sourceFrame.isNull())viewer->restoreSource();
            return;
        }
        const auto raster=viewer->result().size()==detail.image;
        const bool raw=QDir::match(rawFilters,QFileInfo(current).fileName());
        if(!refineRaw && requestViewportRegion())return;
        const bool full=refineRaw || fullDetailRequested || viewer->needsSource() || (raster && viewer->showsPartialSource()) ||
                        (raw && (detail.precision->isChecked() || viewer->displayScale()>=.98));
        editor.request_view(full);
        viewPending=true;
        rendering=true;
        progress.rendering(true);
        timer.start();
    }
    void refresh(bool comparison=false) {
        if(loaded&&!comparison)showPendingSamples();
        detailDelay.stop();
        colorFrame=ColorFrame::None;
        viewPending=false;
        toneDelay.stop();
        previewingTone=false;
        comparisonOnly=comparison && loaded && !rendering;
        if(comparisonOnly){
            previousStatus=statusBar()->currentMessage();
            previousTime=progress.last->text();
        }
        gamma->setEnabled(curve->currentIndex()==2);
        notices->setText(text(editor.warnings()));
        notices->setVisible(!notices->text().isEmpty());
        if (loaded) {
            editor.request(originalPending,comparisonOnly);
            progress.rendering(true);
            rendering=true;
            timer.start();
        }
    }

    void restore(Settings s,bool redraw=true) {
        QScopedValueRollback<bool> guard(updating,true);
        const auto data=QJsonDocument::fromJson(text(editor.recipe_json()).toUtf8()).object();
        decode.recipe(data);
        ui::recipeFilter(detail.denoise,data["denoise"].toString());
        ui::recipeFilter(detail.sharpen,data["sharpen"].toString());
        exposure->setValue(s.exposure);
        curve->setCurrentIndex(s.curve);
        gamma->setValue(s.gamma);
        balance->setText(text(editor.balance()));
        balance->setToolTip(text(editor.balance_hint()));
        profiling->setChecked(s.profiling);
        linear->setChecked(s.linear);
        if(redraw)refresh();
    }

    void change() {
        if (updating) return;
        attempt([this]{
            editor.change({exposure->value(),uint8_t(curve->currentIndex()),gamma->value(),
                           profiling->isChecked(),linear->isChecked()});
            if(loaded) autosave.start();
            refresh();
        });
    }

    QImage paintFrame(bool wait) {
        auto frame=editor.take_frame(wait);
        if (frame.rgb.empty()) return {};
        require(frame.rgb.size()==size_t(frame.width)*frame.height*3, "Tamaño RGB incorrecto");
        // QImage copies odd-width rows to aligned storage before Rust releases frame.
        QImage rgb=QImage(frame.rgb.data(),int(frame.width),int(frame.height),
                          qsizetype(frame.width)*3,QImage::Format_RGB888).copy();
        require(!rgb.isNull(), "No se pudo crear la imagen");
        QImage screen=rgb;
        if(!frame.display.empty()){
            require(frame.display.size()==frame.rgb.size(),"Tamaño ICC incorrecto");
            screen=QImage(frame.display.data(),int(frame.width),int(frame.height),
                          qsizetype(frame.width)*3,QImage::Format_RGB888).copy();
        }
        QImage srgb=rgb;
        if(!frame.colorimetric.empty()) {
            require(frame.colorimetric.size()==frame.rgb.size(),"Tamaño colorimétrico incorrecto");
            srgb=QImage(frame.colorimetric.data(),int(frame.width),int(frame.height),
                        qsizetype(frame.width)*3,QImage::Format_RGB888).copy();
        }
        if(originalPending) {
            before->updateClipping(srgb);
            before->display(screen);
            originalPending=false;
            editor.request(false,comparisonOnly);
            return rgb;
        }
        if(viewPending){
            if(!detailLoadMessage.isEmpty()){
                fullDetailLoaded=true;
                if(statusBar()->currentMessage()==detailLoadMessage)
                    statusBar()->showMessage(tr("Vista previa cargada:")+" "+QFileInfo(current).fileName(),8000);
                detailLoadMessage.clear();
            }
            progress.rendering(false);
            viewPending=rendering=false;
            if(frame.patch){
                viewer->applyRegion(QPoint(int(frame.origin_x),int(frame.origin_y)),screen,srgb,colorimetric);
                return rgb;
            }
            viewer->previewFrame(screen,srgb,detail.image);
            if(colorFrame==ColorFrame::Reduced || screen.size()==detail.image){
                hist->setBins(frame.histogram);
                colorFrame=ColorFrame::None;
            }
            colors.tonePanel.graph->histogram(frame.tone_histogram);
            return rgb;
        }
        if(previewingTone){
            viewer->display(screen);
            viewer->updateClipping(srgb);
            colors.tonePanel.graph->histogram(frame.tone_histogram);
            rendering=false;
            return rgb;
        }
        progress.rendering(false);
        if(!lastManualEdit.isEmpty()){
            // A programmatic optimisation does not replace the duration of
            // the last interactive slider gesture in the status bar.
            progress.last->setText(lastManualEdit);
            lastManualEdit.clear();
        }
        clearProvisional();
        sourcePainted();
        colorimetric=srgb;
        if(!measuredPath.isEmpty()&&measuredPath!=current)edgeAction(6);
        if(detail.recalc->isChecked()&&!edgeRoi.isEmpty()){
            if(tabs->currentIndex()==1 && right->currentIndex()==2)mtfTimer.start();
            else edgeDeferred=true;
        }
        const auto extent=editor.sensor_extent();
        const QSize sensorSize{int(extent[0]),int(extent[1])};
        const auto identity=text(editor.sensor_identity());
        const bool replaced=!pitchIdentity.isEmpty() && pitchIdentity!=identity;
        if(replaced && !edgeRoi.isEmpty())edgeAction(6);
        if(replaced || detail.image.isEmpty() || detail.sensorSize!=sensorSize){
            clearPitch();
            detail.setImage(rgb.size(),sensorSize);
            pitchIdentity=identity;
            if(!sensorSize.isEmpty() && edgeRoi.isEmpty())restoreEdge();
        }else{
            detail.image=rgb.size();
        }
        if(right->currentIndex()==2 && tabs->currentIndex()==1)requestPitch();
        viewer->updateClipping(colorimetric);
        viewer->display(screen);
        if(!editor.is_overview() && chart->currentIndex()>0)viewer->grid(editor.chart(chart->currentIndex()==2));
        auto message=frame.display_status.empty()?QString("Vista RGB sin conversión ICC de monitor"):text(frame.display_status);
        iccFile->setToolTip(message);
        if(initialFrame&&!frame.display_status.empty()){
            // The input profile can also apply an interactive set of
            // development controls. Preserve the actual elapsed render time.
            if(!linkedAdjustment){
                if(!selectionTime.isEmpty())progress.last->setText(selectionTime);
                else if(!retainAdjustmentTime)progress.last->setText("Ultimo ajuste: -- ms");
            }
            linkedAdjustment=false;
            // The reference completes a cache hit before announcing the picker.
            // Rust finishes it asynchronously. Keep the active tool's hint.
            const bool cached=editor.preview_cached();
            const auto status=cached?tr("Vista previa en caché:"):tr("Vista previa cargada:");
            if(!selectedBatchStatus.isEmpty()){
                statusBar()->showMessage(selectedBatchStatus,8000);
                selectedBatchStatus.clear();
            }else statusBar()->showMessage(cached&&viewer->tool==9?pickerHint():status+" "+QFileInfo(current).fileName(),8000);
        }else if(!editMessage.isEmpty()){
            viewer->showDisplayScale();
            statusBar()->showMessage(editMessage);
            progress.last->setText(editTime);
            editMessage.clear();
        }else if(comparisonOnly){
            // A change of viewing mode is not a new edit.
            progress.last->setText(previousTime);
            if(statusBar()->currentMessage()!=previousStatus)statusBar()->showMessage(previousStatus);
        }else if(colorFrame==ColorFrame::None && (previewError.isEmpty() ||
                 statusBar()->currentMessage()!=previewError))statusBar()->showMessage(message);
        previewError.clear();
        comparisonOnly=false;
        if(initialFrame&&(fromStrip||QDir::match(rawFilters,QFileInfo(current).fileName())))warmAdjacent();
        if(refreshedPreview || (editor.preview_cached() && initialFrame && changedPhoto) || panelRefresh){
            panelRefresh=false;
            viewer->showDisplayScale();
            refreshedPreview=false;
        }
        if(!restoredZoom.isEmpty()){
            viewer->scaleText->setText(restoredZoom);
            restoredZoom.clear();
        }
        if(initialFrame){
            // Use the scale of the completed frame, including its crop and rotation.
            viewer->showDisplayScale();
            retainAdjustmentTime=false;
        }
        initialFrame=false;
        if(files->currentItem() && current==files->currentItem()->data(Qt::UserRole).toString()
                && !QDir::match(rawFilters,QFileInfo(current).fileName())
                && files->currentItem()->data(Qt::UserRole+1).isNull())
            setThumbnail(files->currentItem(),QPixmap::fromImage(rgb.scaled(220,220,Qt::KeepAspectRatio,Qt::SmoothTransformation)));
        hist->setBins(frame.histogram);
        colors.tonePanel.graph->histogram(frame.tone_histogram);
        details->setText(text(frame.description));
        rendering=false;
        const auto previousSheet=sampleModel.value("data");
        displaySamples(text(editor.sample_state()));
        const bool restoredSheet=restoringHistory&&previousSheet!=sampleModel.value("data");
        restoringHistory=false;
        if(restoredSheet&&!pendingReadings(sampleModel)){
            sampleDelay.stop();
            if(sampleTable->rowCount())sampleLabel->setText(tr("Color Lab: %1 muestras").arg(sampleTable->rowCount()));
        }else if(sampleTable->rowCount() && !editor.is_overview())sampleDelay.start();
        if(editor.is_overview() && (viewer->needsSource() || sampleTable->rowCount() ||
            fullDetailRequested || detail.precision->isChecked() || compare->isChecked())){
            refineSource();
            return rgb;
        }
        // Keep the full frame for measurements. Interactive edits display
        // the smaller source and its histogram until a full-detail request.
        if(colorFrame==ColorFrame::Interactive && !fullDetailRequested && !viewer->needsSource() &&
                std::max(rgb.width(),rgb.height())>560){
            colorFrame=ColorFrame::Reduced;
            editor.request_view(false);
            viewPending=rendering=true;
            timer.start();
        }else colorFrame=ColorFrame::None;
        return rgb;
    }

    bool returnToStrip=false;
    quint64 previewGeneration=0;
    QString reloadingOutput;
    bool refreshedPreview=false,changedPhoto=false,panelRefresh=false;
    void warmAdjacent(){
        const auto id=++previewGeneration;
        QTimer::singleShot(120,this,[this,id]{
            if(id!=previewGeneration || !loaded || !pending.isEmpty())return;
            const int row=files->currentRow();
            if(row<0||files->item(row)->data(Qt::UserRole).toString()!=current)return;
            QStringList nearby;
            for(int offset:{1,-1,2,-2}){
                if(auto *item=files->item(row+offset)){
                    const auto path=item->data(Qt::UserRole).toString();
                    if(path!=current&&!nearby.contains(path)&&QFileInfo(path).isFile())nearby<<path;
                }
                if(nearby.size()==2)break;
            }
            if(nearby.isEmpty())return;
            const auto recipeText=text(editor.recipe_json());
            const auto input=text(editor.preview_input());
            thumbnails.start([this,id,nearby,recipeText,input]{
                QStringList built,errors;
                for(const auto &file:nearby){
                    try{
                        if(prefetch_preview(bytes(file),bytes(recipeText),bytes(input)))built<<QFileInfo(file).fileName();
                    }catch(const std::exception &e){
                        errors<<QFileInfo(file).fileName()+": "+QString::fromUtf8(e.what());
                    }
                }
                QMetaObject::invokeMethod(this,[this,id,built,errors]{
                    if(id!=previewGeneration)return;
                    if(!built.isEmpty())logPreview("Precarga de vistas previas: "+built.join(", "));
                    if(!errors.isEmpty())logPreview("Aviso: precarga de vista previa omitida: "+errors.first());
                },Qt::QueuedConnection);
            });
        });
    }

    void clearProvisional(){
        previews.clear();
        viewer->showProvisional({});
    }
    void requestProvisional(const QString &file){
        // The strip has its own queue. A directory of slow thumbnails must
        // never delay the selected camera preview.
        previews.start([this,file,id=previewGeneration]{
            const auto frame=embedded_preview(bytes(file));
            const auto &pixels=frame.display.empty()?frame.rgb:frame.display;
            if(pixels.empty())return;
            auto result=QImage(pixels.data(),int(frame.width),int(frame.height),
                                int(frame.width)*3,QImage::Format_RGB888).copy();
            QMetaObject::invokeMethod(this,[this,id,file,result]{
                if(id!=previewGeneration || replacingStrip || pending!=file || result.isNull())return;
                viewer->showProvisional(result);
                statusBar()->showMessage(tr("Vista previa RAW embebida:")+" "+QFileInfo(file).fileName());
            },Qt::QueuedConnection);
        });
    }

    void openImage(const QString &path,const QString &recipePath={},bool strip=false) {
        if (path.isEmpty() || !pending.isEmpty()) return;
        if(!strip || requestedTiff!=path)cancelTiffRequest();
        ++previewGeneration;
        const auto file=QFileInfo(path).absoluteFilePath();
        const bool automatic=recipePath.isEmpty() && QDir::match(rawFilters,QFileInfo(file).fileName()) &&
            !fullDetailRequested && !compare->isChecked() && !detail.precision->isChecked() &&
            !viewer->marking && right->currentIndex()!=2;
        if(automatic)editor.start_overview(bytes(file),strip);
        else if(strip)editor.start_selection(bytes(file));
        else editor.start_image(bytes(file),bytes(recipePath));
        sourcePainted();
        fromStrip=strip;
        awaitImage(file,recipePath,strip);
        if(file!=current && QDir::match(rawFilters,QFileInfo(file).fileName()))
            requestProvisional(file);
    }

    bool readingStrip=false,replacingStrip=false;
    QList<QPointer<QWidget>> suspended;
    void suspendForRead(bool strip){
        readingStrip=strip;
        menuBar()->setEnabled(false);
        if(!strip){centralWidget()->setEnabled(false);return;}
        // Leave the filmstrip and its scroll bars reachable. Disable siblings
        // along the path to the root, preserving individually disabled controls.
        for(QWidget *node=files;node && node!=centralWidget();node=node->parentWidget()){
            auto *parent=node->parentWidget();
            if(!parent)break;
            for(auto *sibling:parent->findChildren<QWidget*>(QString(),Qt::FindDirectChildrenOnly)){
                if(sibling==node || sibling->isWindow() || !sibling->isEnabled())continue;
                suspended.append(sibling);
                sibling->setEnabled(false);
            }
        }
    }
    void resumeAfterRead(){
        for(const auto &widget:suspended)if(widget)widget->setEnabled(true);
        suspended.clear();
        if(!readingStrip)centralWidget()->setEnabled(true);
        readingStrip=replacingStrip=false;
        applyAfterRead.clear();
        menuBar()->setEnabled(true);
    }

    void awaitImage(const QString &file,const QString &recipePath={},bool strip=false) {
        detailLoadMessage.clear();
        previewError.clear();
        detailDelay.stop();
        detailMoved=false;
        toneDelay.stop();
        previewingTone=false;
        editMessage.clear();
        restoredZoom.clear();
        historySource=false;
        colorFrame=ColorFrame::None;
        restoringHistory=false;
        returnToStrip=files->hasFocus();
        viewPending=false;
        clearProvisional();
        pending=file;
        pendingRecipe=recipePath;
        const QFileInfo entry(file);
        const auto fallback=rawFilters.contains("*."+entry.suffix().toLower())?3.:.6;
        double expected=fallback;
        if(!testing||!qEnvironmentVariableIsEmpty("PROBRAW_SETTINGS_DIR")){
            QSettings perf(QSettings::IniFormat,QSettings::UserScope,"ProbRAW","Desktop");
            expected=perf.value("performance/preview_load_seconds_ewma",fallback).toDouble();
        }
        edgeProgress=false;
        lastManualEdit.clear();
        progress.startLoad(entry.fileName(),std::isfinite(expected)&&expected>0.?expected:fallback);
        suspendForRead(strip);
        statusBar()->showMessage("Cargando "+QFileInfo(file).fileName()+"…");
        timer.start();
    }

    void restoreEdit(const QString &message,bool historyChange=false) {
        viewer->arm(0);
        viewer->resetZoom();
        if (editor.decoding()) awaitImage(current);
        else {
            if(loaded){
                editTime=progress.last->text();
                editMessage=message;
                restoringHistory=historyChange;
                if(historyChange)rememberZoom();
                restorePhoto();
            }
            restore(editor.settings());
            if(loaded)autosave.start();
        }
        statusBar()->showMessage(message);
    }

    void history(bool redo) {
        if(!editor.can_undo(redo))return;
        const auto previous=visualSettings();
        const auto file=text(editor.recipe_file());
        editor.undo(redo);
        if(file!=text(editor.recipe_file())){
            displayRecipeFile(text(editor.recipe_file()));
            readRecipeControls();
        }
        if(previous!=visualSettings())historySource=true;
        restoreEdit(redo?"Rehecho":"Deshecho",true);
    }

    void updateBalance() {
        editor.set_balance(bytes(balance->text()),false);
        if (editor.decoding()) awaitImage(current);
        else {
            restore(editor.settings());
            statusBar()->showMessage(loaded
                ? "Balance guardado en la receta. Solo afecta al revelado RAW."
                : "Balance listo para revelar un RAW");
        }
    }

    void endLoad(bool success){
        if(!progress.load.isValid())return;
        const auto elapsed=progress.load.nsecsElapsed()*1.e-9;
        const auto name=QFileInfo(pending).fileName();
        const bool cached=success && editor.preview_cached();
        if(!cached && elapsed>0. && (!testing||!qEnvironmentVariableIsEmpty("PROBRAW_SETTINGS_DIR"))){
            QSettings perf(QSettings::IniFormat,QSettings::UserScope,"ProbRAW","Desktop");
            const auto key="performance/preview_load_seconds_ewma";
            const auto older=perf.value(key,0.).toDouble();
            perf.setValue(key,older>0. && std::isfinite(older)?older*.65+elapsed*.35:elapsed);
        }
        progress.finishLoad(name,success,elapsed,cached);
    }
    void finishImage(bool wait) {
        if(replacingStrip){
            // This was a disposable strip preview. Discard even a successful
            // late result before binding controls or drawing the new selection.
            if(!editor.discard_selection())return;
            refiningSource=false;
            progress.load.invalidate();
            progress.idle();
            pending.clear();
            pendingRecipe.clear();
            resumeAfterRead();
            auto *item=files->currentItem();
            const auto path=item && item->isSelected()?item->data(Qt::UserRole).toString():QString();
            if(path.isEmpty()){
                releaseSelection();
                statusBar()->showMessage(tr("Sin archivo seleccionado"));
                return;
            }
            if(path==current){
                restorePhoto();
                selection->setPath(current);
            }
            stripChanged();
            return;
        }
        QString title;
        try {
            const auto file=text(editor.recipe_file());
            title=text(editor.finish_image(wait));
            if(file!=text(editor.recipe_file())){
                displayRecipeFile(text(editor.recipe_file()));
                readRecipeControls();
            }
            if (title.isEmpty()) return;
            endLoad(true);
        } catch (const std::exception &error) {
            cancelTiffRequest();
            const auto failed=readingStrip?QFileInfo(pending).fileName():QString();
            clearProvisional();
            if(refiningSource){
                refiningSource=false;
                fullDetailRequested=fullDetailLoaded=false;
                requestedPng.clear();
                viewer->arm(0);
                viewer->fitPhoto();
            }
            endLoad(false);
            refreshedPreview=false;
            reloadingOutput.clear();
            selectedBatchStatus.clear();
            switchingICC=false;
            pending.clear();
            resettingRecipe=false;
            selection->setPath(loaded?current:QString());
            restore(editor.settings());
            if(loaded)restorePhoto();
            else setAdjustmentsEnabled(false);
            selectCurrent();
            resumeAfterRead();
            if(!failed.isEmpty()){
                // Keep the failed file in the diagnostic, never in the label
                // of the previous document being redrawn.
                previewError=tr("Error de vista previa: ")+failed;
                logPreview(previewError+" · "+QString::fromUtf8(error.what()));
                statusBar()->showMessage(previewError);
                return;
            }
            throw;
        }
        const auto requested=applyAfterRead;
        resumeAfterRead();
        if(returnToStrip)files->setFocus(Qt::OtherFocusReason);
        if(refiningSource){
            refiningSource=false;
            fullDetailLoaded=true;
            pending.clear();
            paintingSource=true;
            viewer->setEnabled(false);
            before->setEnabled(false);
            initialFrame=true;
            originalPending=compare->isChecked();
            refresh();
            return;
        }
        const QFileInfo info(pending);
        const bool raw=QDir::match(rawFilters,info.fileName());
        const bool batchSync=!reloadingOutput.isEmpty();
        if(raw&&pendingRecipe.isEmpty()){
            if(editor.saved_photo()&&reloadingOutput.isEmpty()&&!switchingICC)
                logPreview("Mochila ProbRAW aplicada: "+info.fileName()+".probraw.json");
            logPreview((editor.preview_cached()?"Vista previa cargada desde caché: ":
                (editor.is_overview()?"RAW previsualizado HQ optimizado (half-size): ":"RAW revelado completo para preview de alta calidad: "))+info.fileName());
        }
        if(!raw&&fullDetailRequested)editor.full_detail();
        fullDetailLoaded=fullDetailRequested;
        if(!raw&&fromStrip)logPreview((editor.preview_cached()?"Vista previa cargada desde caché: ":"Imagen cargada: ")+info.fileName());
        reloadingOutput.clear();
        switchingICC=false;
        selection->setPath(pending);
        pending.clear();
        if(resettingRecipe) showDefaults();
        if (!pendingRecipe.isEmpty()) {
            displayRecipeFile(pendingRecipe);
            readRecipeControls();
        }
        changedPhoto=(loaded||!viewer->result().isNull())&&current!=info.absoluteFilePath();
        retainAdjustmentTime=false;
        selectionTime.clear();
        if((fromStrip && changedPhoto && (!raw || loaded)) || batchSync){
            if(raw)selectionTime=progress.last->text();
            retainAdjustmentTime=!viewer->result().isNull();
        }
        if (current!=info.absoluteFilePath()) {
            viewer->corners.clear();
            viewer->marking=findChild<QRadioButton*>("chartMode")->isChecked();
            updatePoints();
            clearPitch();
            inspector->hide();
            report->clear();
        }
        current=info.absoluteFilePath();
        sampleDelay.stop();sampleTable->clearSelection();sampleTable->setCurrentCell(-1,-1);
        initialFrame=true;
        setWindowTitle(info.fileName()+"  ·  ProbRAW");
        loaded=true;
        resetViewer(fromStrip && changedPhoto);
        chart->setEnabled(true);
        chart->setCurrentIndex(0);
        save->setEnabled(!exporting);
        setDirectory(info.absolutePath());
        tabs->setCurrentIndex(1);
        iccFile->setText("Imagen seleccionada: "+info.fileName()+"\nRGB de la receta sin conversión ICC de monitor.");

        metadata->setEnabled(true);
        clearMetadata();
        if(left->currentWidget()==metadataPage) readMetadata(false);
        restorePhoto();
        autosave.start();
        restore(editor.settings());
        statusBar()->showMessage("Actualizando vista previa…");
        if(!requested.isEmpty() && requested==selectedPaths() && requested.contains(current))
            applyToFiles(false);
    }

    void selectCurrent() {
        int row=-1;
        for(int i=0;i<files->count();++i) {
            if(!current.isEmpty() && files->item(i)->data(Qt::UserRole).toString()==current){row=i;break;}
        }
        QSignalBlocker selecting(files);
        if(row<0 || row!=files->currentRow() || !files->item(row)->isSelected())
            files->setCurrentRow(row);
        previous->setEnabled(row>0);
        next->setEnabled(row>=0 && row+1<files->count() && files->item(row+1)->flags());
    }

    void adjacent(int offset) {
        selectCurrent();
        auto *item=files->item(files->currentRow()+offset);
        if (item) openImage(stripPath(item));
    }

    void showSession(const QString &description, bool opening) {
        const auto data=QJsonDocument::fromJson(description.toUtf8()).object();
        if(opening){
            cancelTiffRequest();
            ++previewGeneration;
            sampleDelay.stop();
            displaySamples(text(editor.sample_state()));
            setChartSelection({});
        }
        sessionRoot=QDir::fromNativeSeparators(data["root"].toString());
        activeDirs=data["directories"].toObject();
        profiles=data["profiles"].toArray();
        const auto name=data["name"].toString();
        batch.populate(data["queue"].toArray(),profiles);
        activeFile=QDir::toNativeSeparators(data["file"].toString());
        session.active->setText("Sesion activa: "+name+"\nRaiz: "+QDir::toNativeSeparators(sessionRoot)+"\nConfiguracion: "+activeFile);
        session.counts[5]->setText(QString::number(queue->rowCount()));
        if (!opening) return;
        loaded=false;
        readControls(data["controls"].toObject());
        recipeChart.clear();
        readProfile(data,true);
        clearPitch();
        session.root->setText(QDir::toNativeSeparators(sessionRoot));
        session.name->setText(name);
        chartStats->setToolTip({});chartStats->setText("Sin datos de carta");patchErrors->setRowCount(0);
        auto saved=data["reference_path"].toString();
        if(QDir::isRelativePath(saved)&&!saved.isEmpty()&&saved!=builtInReference)saved=QDir(sessionRoot).filePath(saved);
        referencePath->setText(saved.isEmpty()?builtInReference:saved);
        listReferences();
        session.light->setText(data["metadata"].toObject()["illumination_notes"].toString());
        session.capture->setText(data["metadata"].toObject()["capture_notes"].toString());
        rendering=false;
        session.paths(activeDirs);
        refreshRecent(true);
        refreshStats();
        standard->click();
        progress.rendering(false);
        current.clear();
        selection->setPath({});
        details->setText("Seleccione una imagen de la sesión");
        hist->clear();
        colors.tonePanel.graph->histogram({});
        inspector->hide();
        report->clear();
        recipe->setText("Receta de la sesión");
        recipe->setToolTip(sessionRoot);
        recipePath->clear();
        resetViewer();
        save->setEnabled(false);
        chart->setCurrentIndex(0);
        chart->setEnabled(false);
        metadata->setEnabled(false);
        clearMetadata();
        restoreProject(data["project"].toObject());
        editor.bind_recipe_file(bytes(recipePath->text()));
        setWindowTitle(name+"  ·  ProbRAW");
        restore(editor.settings());
    }

    #include "project.inc"
    #include "startup.inc"
    void refreshStats() {
        auto root=QDir::fromNativeSeparators(session.root->text().trimmed());
        const bool active=!sessionRoot.isEmpty() && sessionRoot==root;
        session.paths(active?activeDirs:QJsonObject());
        session.updated->setText(root.isEmpty() ? "Sin sesión activa" : "Actualizado para:\n"+QDir::toNativeSeparators(root));
        session.counts[3]->setText(QString::number(profiles.size()));
        session.counts[5]->setText(QString::number(queue->rowCount()));
        auto raw=session.directories[1]->text();
        auto icc=active?activeDirs["profiles"].toString():QDir(root).filePath("00_configuraciones/profiles");
        const QStringList dirs{raw,session.directories[2]->text(),icc,{},raw};
        const QList<QStringList> extensions{rawFilters,{"*.tif","*.tiff"},{"*.icc","*.icm"},{},{"*.probraw.json"}};
        const auto generation=++statsGeneration;
        for(int i:{0,1,2,4}) {
            session.counts[i]->setText("0");
            if(root.isEmpty() || dirs[i].isEmpty() || !QDir(dirs[i]).exists()) continue;
            auto *step=new QTimer(this);
            auto it=std::make_shared<QDirIterator>(dirs[i],extensions[i],QDir::Files,QDirIterator::Subdirectories);
            connect(step,&QTimer::timeout,this,[this,it,i,step,generation,total=0]() mutable {
                if(generation==statsGeneration) {
                    for(int n=0;n<128 && it->hasNext();++n) {it->next();++total;}
                    session.counts[i]->setText(QString::number(total));
                    if(it->hasNext()) return;
                }
                step->stop();
                step->deleteLater();
            });
            step->start(1);
        }
        loadProfiles(active?icc:QString());
        if(auto *out=findChild<QLineEdit*>("profileOutput");out&&!out->isModified()&&!root.isEmpty()){
            auto base=QFileInfo(root).fileName();
            out->setText(QDir::toNativeSeparators(QDir(icc).filePath(base+profileFormat->currentText())));
            out->setProperty("automatic",out->text());
        }
    }

    void activate(const QString &path,bool create) {
        if(path.trimmed().isEmpty()) return;
        auto name=session.name->text(),light=session.light->text(),capture=session.capture->text();
        const auto root=QDir::fromNativeSeparators(path.trimmed());
        const auto opened=text(editor.activate_session(bytes(QFileInfo(root).absoluteFilePath()),create));
        const auto recovered=QJsonDocument::fromJson(opened.toUtf8()).object()["recovery"].toString();
        showSession(opened,true);
        if(!recovered.isEmpty())logPreview(recovered);
        if(create) {
            session.name->setText(name.trimmed().isEmpty()?QDir(root).dirName():name);
            session.light->setText(light);
            session.capture->setText(capture);
            auto stem=session.name->text().trimmed();
            if(!stem.contains('/')&&!stem.contains('\\')&&!stem.contains(':')){
                auto path=QDir(activeDirs["profiles"].toString()).filePath(stem+".icc");
                findChild<QLineEdit*>("profileOutput")->setText(QDir::toNativeSeparators(path));
            }
            savedProject={};
            saveSession();
        }
        try {
            editor.initialize_controls(panelControls());
        } catch(const std::exception &error) {
            // The project remains available for inspection on read-only media.
            const auto warning=QString("No se pudo guardar la sesión: ")+QString::fromUtf8(error.what());
            logPreview(warning);
            statusBar()->showMessage(warning,8000);
            return;
        }
        statusBar()->showMessage(recovered.isEmpty()?"Sesion activa: "+session.name->text():recovered,8000);
    }

    void saveSession() {
        require(!sessionRoot.isEmpty(),"Abra o cree una sesión primero");
        require(QDir(session.root->text().trimmed())==QDir(sessionRoot),"El directorio ha cambiado. Abra la sesión antes de guardar.");
        applyProfile();
        showSession(text(editor.save_session(bytes(session.name->text()),bytes(session.light->text()),bytes(session.capture->text()),projectChanges())),false);
        savedProject=projectFields();
        refreshRecent(true);
        refreshStats();
        statusBar()->showMessage("Sesion guardada: "+activeFile,8000);
    }

    void changeQueue(const QString &action) {
        rust::Vec<rust::String> sources;
        rust::Vec<int32_t> rows;
        QString op=action;
        const int previousCount=queue->rowCount();
        const auto sourceDir=batchInput->text().trimmed().isEmpty()?folder->text():batchInput->text().trimmed();
        require(!sessionRoot.isEmpty(),"Abra una sesión primero");
        if(action=="add") {
            for(const auto &path:selectedPaths())sources.push_back(bytes(path));
            if(sources.empty() && !current.isEmpty()) sources.push_back(bytes(current));
            require(!sources.empty(),"Seleccione imágenes en Ajustar / Aplicar");
        } else if(action=="raw") {
            op="add";
            const QDir origin(sourceDir);
            if(!origin.exists()){QMessageBox::information(this,"Info","Directorio inválido: "+sourceDir);return;}
            auto names=origin.entryList(imageFilters,QDir::Files|QDir::Hidden,QDir::NoSort);
#ifdef Q_OS_WIN
            names.sort(Qt::CaseInsensitive);
#else
            names.sort(Qt::CaseSensitive);
#endif
            for(const auto &file:names)sources.push_back(bytes(origin.absoluteFilePath(file)));
            if(sources.empty()){
                QMessageBox::information(this,"Info","No hay RAW/imagenes compatibles en el directorio.");
                return;
            }
        } else if(action!="clear") {
            if(action=="remove" && !queue->rowCount())return;
            for(const auto &index:queue->selectionModel()->selectedRows()) rows.push_back(index.row());
            if(action=="remove" && rows.empty()){
                QMessageBox::information(this,"Info","Selecciona filas de la cola para quitar.");
                return;
            }
        }
        showSession(text(editor.edit_queue(bytes(op),std::move(sources),std::move(rows),projectChanges())),false);
        savedProject=projectFields();
        const int added=queue->rowCount()-previousCount;
        if(op=="add"){
            const auto tail=action=="raw"?" archivos anadidos desde "+QDir::toNativeSeparators(sourceDir):QString(" elementos anadidos");
            statusBar()->showMessage("Cola actualizada: "+QString::number(added)+tail,8000);
        }else if(op=="clear")statusBar()->showMessage("Cola vaciada",8000);
        else if(op=="assign")statusBar()->showMessage("Cola de la sesión actualizada");
    }

    template<class F> void bind(QAbstractButton *b,F fn) {
        connect(b,&QAbstractButton::clicked,this,[this,fn]{attempt(fn);});
    }
    void prepareSession(const QString &home) {
        auto setPath=[this](QString path) {
            if(path.isEmpty()) return;
            session.root->setText(QDir::toNativeSeparators(path));
            session.name->setText(QDir(path).dirName());
            refreshStats();
        };
        bind(session.choose,[this,setPath]{
            setPath(QFileDialog::getExistingDirectory(this,"Seleccionar directorio",session.root->text()));
        });
        bind(session.use,[this,setPath]{
            auto root=folder->toolTip();
            if(!sessionRoot.isEmpty() && QDir(root)==QDir(activeDirs["raw"].toString())) root=sessionRoot;
            setPath(root);
        });
        bind(session.create,[this]{activate(session.root->text(),true);});
        bind(session.open,[this]{
            auto root=QDir::fromNativeSeparators(session.root->text().trimmed());
            if(root==sessionRoot || (!QFileInfo::exists(QDir(root).filePath("00_configuraciones/session.json"))
                && !QFileInfo::exists(QDir(root).filePath("config/session.json"))))
                root=QFileDialog::getExistingDirectory(this,"Abrir carpeta de sesión",root);
            activate(root,false);
        });
        bind(session.save,[this]{saveSession();});
        bind(session.openRecent,[this]{
            require(!session.recent->currentData().toString().isEmpty(),"No hay una sesión reciente seleccionada");
            activate(session.recent->currentData().toString(),false);
        });
        bind(session.list,[this]{refreshRecent();});
        bind(session.stats,[this]{refreshStats();});
        auto *delay=new QTimer(this);
        delay->setSingleShot(true);
        connect(session.root,&QLineEdit::textEdited,this,[delay]{delay->start(150);});
        connect(delay,&QTimer::timeout,this,[this]{refreshStats();});
        connect(session.root,&QLineEdit::editingFinished,this,[this]{
            if(session.name->text().trimmed().isEmpty()) session.name->setText(QDir(session.root->text()).dirName());
            refreshStats();
        });
        refreshRecent();
        const QDir suggested(QDir(home).filePath("probraw_session"));
        setPath(suggested.absolutePath());
        batchInput->setText(QDir::toNativeSeparators(home));
        batchOutput->setText(QDir::toNativeSeparators(suggested.filePath("02_DRV")));
        recipePath->setText(QDir::toNativeSeparators(suggested.filePath("00_configuraciones/recipe.yml")));
        editor.bind_recipe_file(bytes(recipePath->text()));
        bind(batch.add,[this]{changeQueue("add");});
        bind(batch.raw,[this]{changeQueue("raw");});
        bind(batch.assign,[this]{changeQueue("assign");});
        bind(batch.remove,[this]{changeQueue("remove");});
        bind(batch.clear,[this]{changeQueue("clear");});
        bind(batch.process,[this]{
            if(batchRow>=0){cancelBatch=true;batch.process->setEnabled(false);return;}
            QList<int> rows;
            for(int row=0;row<queue->rowCount();++row) rows<<row;
            processRows(rows);
        });
        connect(queue,&QTableWidget::cellDoubleClicked,this,[this](int row,int){
            attempt([this,row]{
                if(batchRow>=0)return;
                const auto source=queue->item(row,0)->text();
                openImage(QFileInfo(source).isAbsolute() ? source : QDir(sessionRoot).filePath(source));
            });
        });
    }

#include "metadata.inc"

    void prepareInspector() {
        inspector->setFeatures(QDockWidget::DockWidgetClosable);
        auto *body=new QWidget;
        auto *layout=new QVBoxLayout(body);
        auto *row=new QHBoxLayout;
        summary->setTextFormat(Qt::PlainText);
        summary->setWordWrap(true);
        row->addWidget(summary,1);
        search->setPlaceholderText("Buscar en el informe");
        search->setAccessibleName("Buscar en el informe");
        search->setClearButtonEnabled(true);
        search->setMaximumWidth(275);
        auto find=[this] {
            if (search->text().isEmpty()) return;
            if (!report->find(search->text())) {
                report->moveCursor(QTextCursor::Start);
                if (!report->find(search->text())) statusBar()->showMessage("Sin coincidencias",3000);
            }
        };
        connect(search,&QLineEdit::returnPressed,this,find);
        row->addWidget(search);
        row->addWidget(button("Buscar",find));
        layout->addLayout(row);
        report->setReadOnly(true);
        report->setAccessibleName("Informe de inspección");
        report->setFont(QFontDatabase::systemFont(QFontDatabase::FixedFont));
        report->setLineWrapMode(QPlainTextEdit::NoWrap);
        layout->addWidget(report);
        inspector->setWidget(body);
        // This closable report belongs below the tabs. Keeping it in the
        // central layout avoids adding a hidden dock to the shared Qt state.
        centralWidget()->layout()->addWidget(inspector);
        inspector->hide();
    }

    void inspect(int kind,const QString &sidecar={}) {
        if (inspecting>=0 || !pending.isEmpty()) return;
        if ((kind<2 || kind==5) && !loaded) {
            statusBar()->showMessage("Seleccione una imagen para inspeccionarla");
            return;
        }
        if (kind==1 && sidecar.isEmpty()) return;
        editor.start_inspection(uint8_t(kind),bytes(sidecar));
        inspecting=kind;
        inspectedImage=current;
        if (kind==0 || kind==5) {
            timer.start();
            return;
        }
        const QString titles[]={"Metadatos","ProbRAW Proof","Perfil de monitor","Entorno de color","Diagnóstico de herramientas"};
        inspector->setWindowTitle(titles[kind]+(kind<2 ? " · "+QFileInfo(current).fileName() : QString()));
        report->clear();
        search->clear();
        summary->setText("Consultando…");
        inspector->setVisible(true);
        timer.start();
    }

    void chooseProof() {
        if (!loaded || inspecting>=0) return;
        inspect(1,QFileDialog::getOpenFileName(this,"Seleccionar ProbRAW Proof",current+".probraw.proof.json",
                                              "ProbRAW Proof (*.proof.json);;JSON (*.json)"));
    }

    void finishInspection(bool wait) {
        const int kind=inspecting;
        QString message;
        try {
            message=text(editor.finish_inspection(wait));
            if (message.isEmpty()) return;
        } catch (const std::exception &e) {
            inspecting=-1;
            if (kind==0 || kind==5) {
                if (current==inspectedImage) {
                    const int requested=metadataPending;
                    clearMetadata(QString::fromUtf8(e.what()));
                    metadataPending=requested;
                    metadataAll->setPlainText(QString::fromUtf8(e.what()));
                }
                return;
            }
            summary->setText("Consulta no disponible");
            report->setPlainText(QString::fromUtf8(e.what()));
            throw;
        }
        inspecting=-1;
        if (current!=inspectedImage) return;
        if(kind==0 || kind==5) {
            if(metadataPending<0) fillMetadata(message);
            return;
        }
        report->setPlainText(message);
        const auto data=QJsonDocument::fromJson(message.toUtf8()).object();
        const auto status=data["status"].toString();
        if (kind==1) {
            summary->setText(status=="ok"
                ? "Verificación correcta con la clave de la firma. Identidad del firmante sin contrastar."
                : "Verificación fallida. Revise la firma y los archivos asociados.");
        } else if (kind==2) {
            summary->setText((status=="ok" ? "Perfil detectado · "+data["label"].toString()
                                           : QString("Sin perfil detectado · sRGB"))
                             +"   ·   Consulte Estado ICC para ver la conversión activa");
        } else {
            summary->setText((kind==4?QString("Herramientas · "):QString("Entorno de color · "))+status+"   ·   Avisos · "+
                             QString::number(data["warnings"].toArray().size()));
        }
    }

    void displayRecipeFile(const QString &path) {
        editor.bind_recipe_file(bytes(path));
        recipe->setText(path.isEmpty()?QString("Receta por defecto"):QFileInfo(path).fileName());
        recipe->setToolTip(path);
        recipePath->setText(QDir::toNativeSeparators(path));
    }

    // An explicit chart belongs to the loaded recipe. A recipe without a
    // chart inherits the user's session selection, including after undo.
    QString recipeChart, inheritedChart;
    void readRecipeControls() {
        readProfile();
        const auto data=QJsonDocument::fromJson(text(editor.recipe_json()).toUtf8()).object();
        const auto chart=data["chart_reference"].toString().trimmed();
        if(recipeChart.isEmpty() || referencePath->text()!=recipeChart)
            inheritedChart=referencePath->text();
        recipeChart=chart;
        const auto selected=chart.isEmpty()?inheritedChart:chart;
        if(referencePath->text()!=selected){
            referencePath->setText(selected);
            listReferences();
        }
    }

    void openRecipe(const QString &path) {
        if (path.isEmpty()) return;
        const auto settings=editor.load_recipe(bytes(path));
        if(editor.decoding()){
            ++previewGeneration;
            sourcePainted();
            fromStrip=false;
            awaitImage(current,path);
            return;
        }
        displayRecipeFile(path);
        readRecipeControls();
        if(loaded)restorePhoto();
        restore(settings);
        updateEditActions();
        if(loaded)autosave.start();
    }

    void chooseImage() {
        auto patterns=imageFilters;
        for(const auto &mask:imageFilters) patterns<<mask.toUpper();
        const auto filter=QStringLiteral("Imágenes TIFF, PNG, JPEG y RAW (%1)").arg(patterns.join(' '));
        openImage(QFileDialog::getOpenFileName(this,"Abrir imagen",folder->toolTip(),filter));
    }

    void chooseRecipe() {
        openRecipe(QFileDialog::getOpenFileName(this,"Abrir receta",recipePath->text(),"Receta (*.json *.yml *.yaml)"));
    }

    void writeRecipe() {
        const auto path=QFileDialog::getSaveFileName(this,"Guardar receta",recipePath->text().isEmpty()?QString("recipe.yml"):recipePath->text(),"JSON (*.json);;YAML (*.yml *.yaml)");
        if (!path.isEmpty()) {
            auto saved=text(editor.save_control_recipe(bytes(path),bytes(referencePath->text()),profileSetup()));
            displayRecipeFile(saved);
            statusBar()->showMessage("Receta guardada en "+saved);
        }
    }

    // The filmstrip binds the incoming controls before it decodes the photo.
    // A save request must never fall back to the raster still on screen.
    QString requestedTiff;
    quint64 tiffRequestId=0;
    bool tiffDialog=false;
    QString waitingForTiff() const {
        return tr("Se abrirá la exportación al cargar la imagen.")+" "+QFileInfo(requestedTiff).fileName();
    }
    void cancelTiffRequest(){
        // Browsing an empty folder may not produce a new preview status.
        // Never keep promising a chooser when its request has been dropped.
        if(!requestedTiff.isEmpty() && statusBar()->currentMessage()==waitingForTiff())
            statusBar()->showMessage(tr("Exportación cancelada al cambiar de imagen."),8000);
        requestedTiff.clear();
        ++tiffRequestId;
    }
    void finishTiffRequest(){
        if(requestedTiff.isEmpty() || editor.selecting() || editor.decoding() ||
           !pending.isEmpty() || rendering || previewingTone)return;
        const auto source=requestedTiff;
        requestedTiff.clear();
        if(!loaded || source!=current || initialFrame)return;
        // A modal chooser runs its own event loop. Leave tick() first, and
        // reject a change of selection even if it eventually returns to B.
        QTimer::singleShot(0,this,[this,source,id=tiffRequestId]{
            if(id==tiffRequestId && isVisible() && loaded && current==source &&
               pending.isEmpty() && !editor.selecting())
                attempt([this]{exportFile();});
        });
    }
    void exportFile() {
        if(exporting || tiffDialog)return;
        auto *item=files->currentItem();
        const auto target=item && item->isSelected()?item->data(Qt::UserRole).toString():QString();
        cancelTiffRequest();
        if(editor.selecting() || readingStrip){
            if(!target.isEmpty() && !replacingStrip && (pending.isEmpty() || pending==target)){
                requestedTiff=target;
                statusBar()->showMessage(waitingForTiff());
            }
            return;
        }
        if(!loaded || !pending.isEmpty() || (!target.isEmpty() && target!=current))return;
        const auto source=current;
        const auto id=tiffRequestId;
        QScopedValueRollback<bool> choosing(tiffDialog,true);
        const QFileInfo info(source);
        auto destination=info.absoluteDir();
        if(!batchOutput->text().isEmpty()) destination=QDir(batchOutput->text());
        const auto output=destination.filePath(info.completeBaseName()+"_revelado.tiff");
        const auto path=QFileDialog::getSaveFileName(this,"Exportar TIFF",output,"TIFF RGB 16 bits (*.tiff *.tif)");
        if (path.isEmpty()) return;
        if(id!=tiffRequestId || !loaded || current!=source || !pending.isEmpty() || editor.selecting()){
            statusBar()->showMessage(tr("Exportación cancelada al cambiar de imagen."),8000);
            return;
        }
        editor.start_derivative(bytes(source),bytes(path),bytes(decode.compression->currentData().toString()),
                                decode.workers->value(),panelControls());
        exporting=true;
        save->setEnabled(false);
        statusBar()->showMessage("Exportando TIFF…");
        timer.start();
    }

    void compareReports(bool showDetails=false) {
        const auto paths=QFileDialog::getOpenFileNames(this,"Comparar reportes QA de sesion",
            folder->toolTip(),"Reportes JSON (*.json);;Todos (*)");
        if(paths.isEmpty())return;
        rust::Vec<rust::String> inputs;
        for(const auto &path:paths)inputs.push_back(rust::String(bytes(QDir::toNativeSeparators(path))));
        try {
            const auto result=editor.compare(std::move(inputs));
            profileOutput->setPlainText(text(result.report));
            profileSummary->setText(text(result.summary));
            statusBar()->showMessage(text(result.status),8000);
        } catch(const std::exception &e) {
            QMessageBox::warning(this,"Comparacion QA",QString::fromUtf8(e.what()));
            return;
        }

        // Keep the optional large view from Diagnostics. The ICC menu writes
        // directly to the profile panel, leaving the selected profile alone.
        if(!showDetails){
            if(profileSummary->isVisible()){
                QTimer::singleShot(0,this,[this]{
                    if(auto *area=qobject_cast<QScrollArea*>(right->widget(0));
                       area && profileSummary->isVisible())
                        area->verticalScrollBar()->setValue(area->verticalScrollBar()->maximum());
                });
            }
            return;
        }
        QDialog dialog(this);
        dialog.setWindowTitle("Comparación de informes QA");
        auto *layout=new QVBoxLayout(&dialog);
        layout->addWidget(ui::note<ui::ProfileNote>(profileSummary->text()));
        auto *edit=new QPlainTextEdit(profileOutput->toPlainText());
        edit->setReadOnly(true);
        edit->setFont(QFontDatabase::systemFont(QFontDatabase::FixedFont));
        layout->addWidget(edit);
        dialog.resize(760,540);
        dialog.exec();
    }

    void installDirectoryModel() {
        auto *previous=fs;
        auto *selection=tree->selectionModel();
        fs=new QFileSystemModel(this);
        fs->setOption(QFileSystemModel::DontResolveSymlinks);
        fs->setOption(QFileSystemModel::DontUseCustomDirectoryIcons);
        fs->setOption(QFileSystemModel::DontWatchForChanges);
        fs->setFilter(QDir::AllDirs|QDir::NoDotAndDotDot);
        tree->setModel(fs);
        for(int n=1;n<=3;++n) tree->hideColumn(n);
        if(selection)selection->deleteLater();
        if(previous)previous->deleteLater();
    }

    // QFileSystemModel caches even expanded directories while watchers are
    // disabled. Rebuild only the tree, leaving the open image and edits alone.
    void refreshExplorer() {
        const auto oldRoot=fs->rootPath();
        const auto selected=fs->filePath(tree->currentIndex());
        QStringList expanded;
        QList<QModelIndex> parents;
        if(tree->rootIndex().isValid())parents.append(tree->rootIndex());
        while(!parents.isEmpty()){
            const auto parent=parents.takeFirst();
            for(int i=0;i<fs->rowCount(parent);++i){
                const auto child=fs->index(i,0,parent);
                if(tree->isExpanded(child)){
                    expanded.append(fs->filePath(child));
                    parents.append(child);
                }
            }
        }

        installDirectoryModel();
        reloadRoots();
        if(oldRoot.isEmpty() || oldRoot!=fs->rootPath())return;
        for(const auto &path:expanded)
            if(QFileInfo(path).isDir())tree->expand(fs->index(path));
        if(!selected.isEmpty() && QFileInfo(selected).isDir()){
            const auto index=fs->index(selected);
            if(index.isValid() && index!=tree->rootIndex())tree->setCurrentIndex(index);
        }
    }

    void addRoot(const QString &root) {
        const auto display=QDir::toNativeSeparators(root);
        drives->addItem(display,root);
        drives->setItemData(drives->count()-1,display,Qt::ToolTipRole);
    }

    void reloadRoots() {
        QSignalBlocker guard(drives);
        drives->clear();
        if (!demoRoot.isEmpty()) addRoot(demoRoot);
        else {
            QStringList roots;
            for (const auto &drive:QDir::drives()) roots<<drive.absoluteFilePath();
            for (const auto &volume:QStorageInfo::mountedVolumes())
                if(volume.isValid() && volume.isReady())roots<<volume.rootPath();
            roots.removeDuplicates();
            roots.sort();
            for (const auto &root:roots) addRoot(root);
        }
        const auto active=folder->toolTip();
        if(!active.isEmpty()){
            if(QFileInfo(active).isDir())positionTree(active);
            else {
                // Do not manufacture a missing mount or change the work folder.
                auto parent=QFileInfo(active).absolutePath();
                while(!QFileInfo(parent).isDir()){
                    const auto next=QFileInfo(parent).absolutePath();
                    if(next==parent)break;
                    parent=next;
                }
                if(QFileInfo(parent).isDir())positionTree(parent);
                statusBar()->showMessage(tr("Directorio no encontrado:")+" "+QDir::toNativeSeparators(active),8000);
            }
        }
        drives->setToolTip(drives->currentText());
    }

    void positionTree(const QString &directory) {
        QString root=QStorageInfo(directory).rootPath();
        if (!demoRoot.isEmpty() && (directory==demoRoot || directory.startsWith(demoRoot+"/"))) root=demoRoot;
        if(root.isEmpty()) root=QDir::rootPath();
        QSignalBlocker guard(drives);
        if(drives->findData(root)<0) addRoot(root);
        drives->setCurrentIndex(drives->findData(root));
        drives->setToolTip(drives->currentText());
#ifndef Q_OS_WIN
        // The drive selector shows the mount point. The tree is scoped to the
        // active session or the nearest project, otherwise to this folder.
        if(demoRoot.isEmpty()) {
            auto resolved=QDir(directory).canonicalPath();
            root=resolved.isEmpty()?directory:resolved;
            const auto sessionPath=sessionRoot.isEmpty()?QString():QDir(sessionRoot).canonicalPath();
            if(!sessionPath.isEmpty() && (root==sessionPath || root.startsWith(sessionPath+"/")))
                root=sessionPath;
            else {
                QDir candidate(root);
                do {
                    if(QFileInfo(candidate.filePath("00_configuraciones")).isDir()
                        && QFileInfo(candidate.filePath("01_ORG")).isDir()
                        && QFileInfo(candidate.filePath("02_DRV")).isDir()){
                        root=candidate.absolutePath();
                        break;
                    }
                } while(candidate.cdUp());
            }
        }
#endif
        if(fs->rootPath()!=root || !tree->rootIndex().isValid())
            tree->setRootIndex(fs->setRootPath(root));
        const auto resolvedDirectory=QDir(directory).canonicalPath();
        const auto index=fs->index(resolvedDirectory.isEmpty()?directory:resolvedDirectory);
        if(!index.isValid() || index==tree->rootIndex()) { tree->clearSelection(); return; }
        tree->setCurrentIndex(index);
        for(auto ancestor=index.parent();ancestor.isValid() && ancestor!=tree->rootIndex();ancestor=ancestor.parent())
            tree->expand(ancestor);
        tree->scrollTo(index,QAbstractItemView::PositionAtCenter);
    }
#include "markers.inc"
    int labelHeight() const { return std::max(18,files->fontMetrics().lineSpacing()+6); }
    int badgeHeight() const { return std::clamp(int(std::nearbyint(thumbSize->value()*.17)),12,22); }
    void setThumbnail(QListWidgetItem *item,const QPixmap &source={}) {
        if(lazyStrip && !stripTiles.contains(item->data(Qt::UserRole).toString()))return;
        if(!source.isNull()) item->setData(Qt::UserRole+1,source);
        int width=thumbSize->value();
        auto raw=item->data(Qt::UserRole+1).value<QPixmap>();
        auto icon=raw.isNull()?style()->standardIcon(QStyle::SP_FileIcon):QIcon(raw);
        const QPixmap image=icon.pixmap(width,width);
        int label=labelHeight();
        QPixmap tile(width,image.height()+label+badgeHeight());
        tile.fill(Qt::transparent);
        QPainter painter(&tile);
        painter.setRenderHint(QPainter::Antialiasing);
        painter.drawPixmap((width-image.width())/2,0,image);
        painter.setPen(QColor("#e6e6e6"));
        painter.drawText(QRectF(4,image.height(),width-8,label),Qt::AlignCenter,
                         painter.fontMetrics().elidedText(item->data(Qt::AccessibleTextRole).toString(),Qt::ElideMiddle,width-8));
        paintMarkers(painter,image.height()+label,width,badgeHeight(),item->data(Qt::UserRole+2).toInt());
        painter.end();
        if(!lazyStrip)item->setSizeHint(tile.size()+QSize(8,8));
        item->setIcon(tile);
    }
    void thumbnail(int row,const QString &file) {
        // Removing a missing file can shift every later row during a decode.
        auto index=std::make_shared<QPersistentModelIndex>(files->model()->index(row,0));
        stripTiles.insert(file,index);
        const std::weak_ptr<QPersistentModelIndex> ticket=index;
        const auto work=activeDirs["work"].toString();
        thumbnails.start([this,ticket,file,id=generation,side=thumbSize->value(),root=sessionRoot,work]{
            if(ticket.expired())return;
            auto deliver=[this,ticket,file,id,side](QImage result){
                if(result.isNull() || ticket.expired())return;
                QMetaObject::invokeMethod(this,[this,ticket,file,id,side,result=std::move(result)]{
                    auto target=ticket.lock();
                    if(!target || !target->isValid() || id!=generation || side!=thumbSize->value())return;
                    if(auto *item=files->item(target->row());item && item->data(Qt::UserRole).toString()==file)
                        setThumbnail(item,QPixmap::fromImage(result));
                },Qt::QueuedConnection);
            };
            if(QDir::match(imageFilters,QFileInfo(file).fileName())){
                auto frame=thumbnail_raster(bytes(file),side,bytes(root),bytes(work));
                if(!frame.rgb.empty()){
                    auto result=QImage(frame.rgb.data(),int(frame.width),int(frame.height),
                                       int(frame.width)*3,QImage::Format_RGB888).copy();
                    deliver(std::move(result));
                }
            }
        });
    }
    void discardTile(const TileIndex &index){
        if(!index->isValid())return;
        auto *item=files->item(index->row());
        item->setIcon({});
        item->setData(Qt::UserRole+1,{});
        item->setData(Qt::UserRole+2,{});
    }
    // Icon mode uses a single non-wrapping row, in model order.
    int tileAtOrAfter(int x) const {
        int first=0, end=files->count();
        while(first<end){
            const int mid=first+(end-first)/2;
            if(files->visualItemRect(files->item(mid)).right()<x) first=mid+1;
            else end=mid;
        }
        return first;
    }
    void updateVisibleTiles(){
        if(!lazyStrip || (testing && demoRoot.isEmpty()))return;
        // Prefetch one viewport to each side without scanning the folder.
        const int width=files->viewport()->width();
        const int first=tileAtOrAfter(-width);
        int end=first;
        while(end<files->count() && files->visualItemRect(files->item(end)).left()<=2*width)++end;
        for(auto it=stripTiles.begin();it!=stripTiles.end();){
            const int row=it.value()->row();
            if(row>=first && row<end){ ++it; continue; }
            discardTile(it.value());
            it=stripTiles.erase(it);
        }
        for(int row=first;row<end;++row){
            auto *item=files->item(row);
            const auto path=item->data(Qt::UserRole).toString();
            if(stripTiles.contains(path))continue;
            thumbnail(row,path);
            item->setData(Qt::UserRole+2,int(thumbnail_badges(bytes(path))));
            setThumbnail(item);
        }
    }
    void sizeStripCells(){
        const int width=thumbSize->value();
        const QSize size(width+8,width+labelHeight()+badgeHeight()+8);
        for(int i=0;i<files->count();++i)files->item(i)->setSizeHint(size);
    }
    QTimer selectionDelay;
    bool fromStrip=false;
    bool retainAdjustmentTime=false;
    QString selectionTime,selectedBatchStatus;
    void releaseSelection(){
        cancelTiffRequest();
        selectionDelay.stop();
        clearProvisional();
        sourcePainted();
        selectedBatchStatus.clear();
        if(!loaded){
            editor.select_controls("");
            setAdjustmentsEnabled(false);
            selection->setPath({});
            return;
        }
        editor.release_selection();
        ++previewGeneration;
        autosave.stop();
        toneDelay.stop();
        sampleDelay.stop();
        mtfTimer.stop();
        metadataPending=-1;
        rendering=false;
        originalPending=false;
        previewingTone=viewPending=false;
        loaded=false;
        current.clear();
        // Keep the last image on screen as in the original browser, but
        // detach its editable state, readouts, markers and pending work.
        selection->setPath({});
        setWindowTitle(sessionRoot.isEmpty()?tr("ProbRAW - Ajuste paramétrico RAW"):
                       session.name->text()+"  ·  ProbRAW");
        clearActiveICC();
        setAdjustmentsEnabled(false);
        save->setEnabled(false);
        metadata->setEnabled(false);
        clearMetadata();
        inspector->hide();
        report->clear();
        hist->clear();
        viewer->showDisplayScale();
        viewer->updateClipping({});
        before->updateClipping({});
        viewer->corners.clear();
        viewer->arm(0);
        updatePoints();
        if(!edgeRoi.isEmpty())edgeAction(6);
        clearPitch();
        displaySamples(text(editor.sample_state()));
        updateEditActions();
    }
    void browseDirectory(const QString &value,bool reload=false){
        if(value.isEmpty())return;
        auto path=QDir(value).canonicalPath();
        if(path.isEmpty())
            path=QDir::fromNativeSeparators(text(relocated_path(bytes(QDir(value).absolutePath()),true)));
        if(path.isEmpty()){
            statusBar()->showMessage("Directorio no encontrado: "+QDir::toNativeSeparators(value),8000);
            return;
        }
        if(!reload && is_project(bytes(path)))path=QDir(QDir(path).filePath("01_ORG")).canonicalPath();
        // A reload can keep the last status, except for a save request
        // that releaseSelection() is about to cancel.
        const bool restoreMessage=reload && requestedTiff.isEmpty();
        auto message=statusBar()->currentMessage();
        const auto old=files->currentItem();
        const bool selected=old&&old->isSelected()&&loaded&&old->data(Qt::UserRole).toString()==current;
        const auto name=QFileInfo(current).fileName();
        const bool saved=selected&&editor.saved_photo();
        releaseSelection();
        if(saved)logPreview("Mochila ProbRAW aplicada: "+name+".probraw.json");
        if(reload && selected)message="Seleccionado: "+name+". Cargando vista previa...";
        setDirectory(path,true);
        if(restoreMessage)statusBar()->showMessage(message,8000);
    }
    void setDirectory(const QString &value,bool force=false) {
        if(value.isEmpty()) return;
        const QDir dir(QDir::fromNativeSeparators(value));
        require(dir.exists(),"La carpeta no está disponible");
        const auto path=dir.absolutePath();
        const bool changed=path!=folder->toolTip();
        if(!force && !changed) { selectCurrent(); return; }
        folder->setText(QDir::toNativeSeparators(path));
        folder->setToolTip(path);
        folder->setAccessibleName(folder->text());
        if(isVisible() && !updating)statusBar()->showMessage("Directorio actual: "+QDir::toNativeSeparators(path),8000);
        if(!testing || !demoRoot.isEmpty()) positionTree(path);
        if(!testing)windowSettings.setValue("browser/last_dir",QDir::toNativeSeparators(path));
        ++generation;
        stripDelay.stop();
        stripTiles.clear();
        lazyStrip=false;
        thumbnails.clear();
        QSignalBlocker populating(files);
        files->clear();
        if(changed)files->horizontalScrollBar()->setValue(0);
        try {
            for(const auto &name:probraw::filmstrip(bytes(path)))files->addItem(text(name));
        }catch(const std::exception &error){
            logPreview("No se pudo listar carpeta: "+QString::fromUtf8(error.what()));
        }
        lazyStrip=files->count()>500;
        if(lazyStrip)sizeStripCells();
        for(int i=0;i<files->count();++i) {
            auto *item=files->item(i);
            auto file=dir.filePath(item->text());
            item->setData(Qt::UserRole,file);
            item->setData(Qt::AccessibleTextRole,item->text());
            item->setTextAlignment(Qt::AlignHCenter);
            item->setText("");
            item->setToolTip(file);
            if(!lazyStrip){
                item->setData(Qt::UserRole+2,int(thumbnail_badges(bytes(file))));
                setThumbnail(item);
            }
        }
        // Coalesce directory changes before populating the thumbnail cache.
        if(!testing || !demoRoot.isEmpty())QTimer::singleShot(220,this,[this,id=generation]{
            if(id!=generation)return;
            if(lazyStrip){updateVisibleTiles();return;}
            for(int i=0;i<files->count();++i){
                const auto file=files->item(i)->data(Qt::UserRole).toString();
                if(!file.isEmpty())thumbnail(i,file);
            }
        });
        selectCurrent();
        if(!loaded && sessionRoot.isEmpty()) references->setText(QDir::toNativeSeparators(path));
    }
    void pickDirectory() {
        const auto path=QFileDialog::getExistingDirectory(this,"Abrir carpeta",folder->toolTip());
        if(path.isEmpty()) return;
        browseDirectory(path);
        tabs->setCurrentIndex(1);
    }
    std::function<bool(const QUrl&)> openDirectoryUrl=QDesktopServices::openUrl;

    void folderMenu(const QPoint &pos) {
        const auto index=tree->indexAt(pos);
        QString path=index.isValid()?fs->filePath(index):QString();
        if(!path.isEmpty() && QFileInfo(path).isDir())tree->setCurrentIndex(index);
        else path=folder->toolTip();
        QMenu menu(this);
        auto *action=menu.addAction(tr("Abrir en el explorador del sistema"));
        action->setEnabled(!path.isEmpty() && QFileInfo(path).isDir());
        connect(action,&QAction::triggered,this,[this,path]{
            const auto name=QDir::toNativeSeparators(path);
            QString message;
            if(path.isEmpty() || !QFileInfo(path).isDir())
                message=tr("Directorio no encontrado:");
            else if(openDirectoryUrl(QUrl::fromLocalFile(path)))
                message=tr("Carpeta abierta en el explorador del sistema:");
            else
                message=tr("No se pudo abrir el explorador del sistema para:");
            statusBar()->showMessage(message+" "+name,8000);
        });
        menu.exec(tree->viewport()->mapToGlobal(pos));
    }

    QWidget *leftPane() {
        left->setDocumentMode(true);
        left->setTabPosition(QTabWidget::West);
        left->setMinimumWidth(40);
        left->setSizePolicy(QSizePolicy::Ignored,QSizePolicy::Expanding);
        auto *browser=new ExplorerBox;
        auto *col=new QVBoxLayout(browser);
        auto *label=new QLabel("Unidad / raiz");
        label->setBuddy(drives);
        drives->setAccessibleName(label->text());
        auto *refresh=button("Actualizar",[this]{refreshExplorer();});
        refresh->setObjectName("refreshStorage");
        col->addWidget(new ui::ControlRows({label,drives,refresh},3));
        folder->setWordWrap(true);
        folder->setTextFormat(Qt::PlainText);
        folder->setStyleSheet("font-size:12px; color:#d8d8d8;");
        col->addWidget(folder);
        tree->setHeaderHidden(true);
        tree->setMinimumHeight(260);
        tree->setContextMenuPolicy(Qt::CustomContextMenu);
        connect(tree,&QTreeView::customContextMenuRequested,this,&Window::folderMenu);
        installDirectoryModel();
        col->addWidget(tree,1);
        connect(tree,&QTreeView::clicked,this,[this](const QModelIndex &index){
            attempt([this,index]{browseDirectory(fs->filePath(index));});
        });
        connect(drives,&QComboBox::activated,this,[this]{attempt([this]{browseDirectory(drives->currentData().toString());});});
        left->addTab(browser,"Explorador");

        auto *analysis=new QGroupBox("Diagnóstico de imagen");
        auto *info=new QVBoxLayout(analysis);
        details->setWordWrap(true);
        info->addWidget(details);
        chart->addItems({"Sin rejilla","ColorChecker 24","IT8 (120)"});
        chart->setEnabled(false);
        info->addWidget(new QLabel("Carta a cuadro completo"));
        info->addWidget(chart);
        connect(chart,&QComboBox::currentIndexChanged,this,[this](int n){
            viewer->grid({});
            if (n) attempt([this,n]{if(!refineSource())viewer->grid(editor.chart(n==2));});
        });
        info->addWidget(button("Verificar Proof…",[this]{chooseProof();}));
        info->addWidget(button("Perfil de monitor",[this]{inspect(2);}));
        info->addWidget(button("Entorno de color",[this]{inspect(3);}));
        info->addWidget(button("Comparar informes QA…",[this]{compareReports(true);}));
        info->addStretch();
        previous=button("Anterior",[this]{adjacent(-1);});
        next=button("Siguiente",[this]{adjacent(1);});
        auto *navigation=new QHBoxLayout;
        navigation->addWidget(previous);
        navigation->addWidget(next);
        info->addLayout(navigation);
        auto *panel=new QWidget;
        auto *diagnostics=ui::column(panel,4);
        diagnostics->addWidget(analysisTabs);
        analysisTabs->addTab(ui::scroll(analysis),"Imagen");
        analysisTabs->addTab(buildChartDiagnostics(),"Carta");
        analysisTabs->addTab(buildGamut(),"Gama 3D");
        analysisTabs->addTab(ui::formScroll(buildSamples()),"Muestras");
        left->addTab(panel,"Diagnóstico");
        buildMetadata();
        events->setReadOnly(true);
        events->setMaximumBlockCount(2000);
        events->setPlaceholderText("Trazas de previsualización y procesos");
        left->addTab(events,"Log");
        connect(left,&QTabWidget::tabBarClicked,this,[this]{
            auto widths=split->sizes();
            if(widths[0]<64) split->setSizes({260,std::max(420,split->width()-260-widths[2]),widths[2]});
        });
        return left;
    }
    #include "filmstrip.inc"
    void stripChanged(){
        cancelTiffRequest();
        auto *loadSelection=&selectionDelay;
        const auto group=files->selectedItems();
        auto *item=files->currentItem();
        // Ctrl-click can leave the current index on a deselected row.
        // Keep the displayed file if it is still selected. Never edit a
        // removed row on behalf of a different selected thumbnail.
        if(!group.isEmpty() && (!item || !item->isSelected())){
            item=group.first();
            for(auto *candidate:group)
                if(candidate->data(Qt::UserRole).toString()==current){item=candidate;break;}
            const QSignalBlocker block(files);
            files->setCurrentItem(item,QItemSelectionModel::NoUpdate);
        }
        if(readingStrip){
            // Never carry a pending shortcut over to a new selection.
            applyAfterRead.clear();
            const auto path=item && item->isSelected()?item->data(Qt::UserRole).toString():QString();
            if(path!=pending){
                replacingStrip=true;
                clearProvisional();
                loadSelection->stop();
                requestedPng.clear();
                selection->setPath(path);
                statusBar()->showMessage(path.isEmpty()?tr("Sin archivo seleccionado"):tr("Seleccionado: ")+QFileInfo(path).fileName());
            }
            return;
        }
        if(group.isEmpty() && !updating && pending.isEmpty() && !editor.decoding()){
            attempt([this]{
                releaseSelection();
                statusBar()->showMessage(tr("Sin archivo seleccionado"));
            });
            return;
        }
        // Bind controls at the click. Only image decoding is delayed:
        // a direct export or a slider move can arrive in the meantime.
        if(!updating && pending.isEmpty() && !editor.decoding()){
            const auto path=item && item->isSelected()?stripPath(item):QString();
            const bool changed=path!=current && QFileInfo(path).isFile();
            if(path!=current)clearProvisional();
            if(!requestedPng.isEmpty() && requestedPng!=path)requestedPng.clear();
            if(changed || editor.selecting()){
                try{
                    editor.select_controls(changed?bytes(path):std::string{});
                }catch(const std::exception &e){
                    loadSelection->stop();
                    cancelTiffRequest();
                    selectCurrent();
                    // A rejected sidecar must not leave the controls of
                    // another queued thumbnail bound to the active file.
                    attempt([this]{
                        editor.select_controls("");
                        if(loaded)restorePhoto();
                        else setAdjustmentsEnabled(false);
                    });
                    selection->setPath(loaded?current:QString());
                    statusBar()->showMessage(QString::fromUtf8(e.what()),8000);
                    return;
                }
                detailDelay.stop();toneDelay.stop();detailMoved=false;
                selectedBatchStatus.clear();
                restorePhoto();
                const auto selected=changed?path:current;
                selection->setPath(selected);
                if(!selected.isEmpty())
                    statusBar()->showMessage("Seleccionado: "+QFileInfo(selected).fileName()+". Cargando vista previa...",8000);
            }
        }
        if(item && item->isSelected() && loaded && pending.isEmpty() && !updating &&
                current==item->data(Qt::UserRole).toString())
            statusBar()->showMessage("Seleccionado: "+QFileInfo(current).fileName()+". Cargando vista previa...",8000);
        if(group.size()==1 || (group.size()>1&&item&&item->isSelected()&&
             current!=item->data(Qt::UserRole).toString()))loadSelection->start();
        else if(group.size()>1&&loaded&&item&&item->isSelected()&&
                current==item->data(Qt::UserRole).toString()&&
                !editor.decoding()&&pending.isEmpty()&&!updating){
            if(editor.saved_photo()){
                restorePhoto();
                logPreview("Mochila ProbRAW aplicada: "+QFileInfo(current).fileName()+".probraw.json");
            }
            loadSelection->start();
        }else loadSelection->stop();
    }
    QWidget *filmstrip(){
        auto *strip=new QWidget;
        auto *col=ui::column(strip,0,4);
        auto *row=new QHBoxLayout;
        row->setContentsMargins(4,0,4,0);
        row->addWidget(new QLabel("Miniaturas"));
        thumbSize->setRange(72,220);
        thumbSize->setSingleStep(8);
        thumbSize->setPageStep(16);
        row->addWidget(thumbSize,1);
        auto *sizeLabel=new QLabel;
        sizeLabel->setMinimumWidth(48);
        sizeLabel->setAlignment(Qt::AlignRight|Qt::AlignVCenter);
        row->addWidget(sizeLabel);
        col->addLayout(row);
        files->setViewMode(QListView::IconMode);
        files->setFlow(QListView::LeftToRight);
        files->setWrapping(false);
        files->setResizeMode(QListView::Adjust);
        files->setMovement(QListView::Static);
        files->setSpacing(2);
        files->setWordWrap(false);
        files->setUniformItemSizes(false);
        files->setVerticalScrollMode(QAbstractItemView::ScrollPerPixel);
        files->setHorizontalScrollBarPolicy(Qt::ScrollBarAsNeeded);
        files->setTextElideMode(Qt::ElideMiddle);
        files->setHorizontalScrollMode(QAbstractItemView::ScrollPerPixel);
        files->setVerticalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
        files->setSelectionMode(QAbstractItemView::ExtendedSelection);
        files->setStyleSheet("QListWidget {background-color:#262626;border:1px solid #4a4a4a;padding:2px;}"
                             "QListWidget::item {background-color:#242424;border:1px solid #454545;color:#e6e6e6;margin:0;padding:3px 4px;}"
                             "QListWidget::item:selected {border:2px solid #d8d8d8;background-color:#303030;}");
        stripDelay.setSingleShot(true);
        connect(&stripDelay,&QTimer::timeout,this,[this]{updateVisibleTiles();});
        auto scroll=[this]{if(lazyStrip)stripDelay.start(60);};
        connect(files->horizontalScrollBar(),&QScrollBar::valueChanged,this,scroll);
        connect(files->horizontalScrollBar(),&QScrollBar::rangeChanged,this,scroll);
        auto *reloadTiles=new QTimer(this);
        reloadTiles->setSingleShot(true);
        connect(reloadTiles,&QTimer::timeout,this,[this]{
            if(lazyStrip){updateVisibleTiles();return;}
            for(int i=0;i<files->count();++i){
                auto path=files->item(i)->data(Qt::UserRole).toString();
                if(QDir::match(imageFilters,QFileInfo(path).fileName()))
                    thumbnail(i,path);
            }
        });
        connect(thumbSize,&QSlider::valueChanged,this,[this,sizeLabel,reloadTiles](int size){
            if(files->count())reloadTiles->start(220);
            // An absolute pixel offset would drift hundreds of files when
            // resizing a long strip. Preserve the subject or the visible run.
            auto *bar=files->horizontalScrollBar();
            const bool atStart=bar->value()==0, atEnd=bar->value()==bar->maximum();
            const auto area=files->viewport()->rect();
            auto *anchor=files->currentItem();
            const bool selected=anchor && anchor->isSelected() && area.intersects(files->visualItemRect(anchor));
            if(!selected)anchor=files->item(tileAtOrAfter(area.width()/2));
            sizeLabel->setText(QString::number(size)+"px");
            files->setIconSize({size,size+labelHeight()+badgeHeight()});
            files->setGridSize({});
            if(lazyStrip){
                for(const auto &index:std::as_const(stripTiles))discardTile(index);
                stripTiles.clear();
                sizeStripCells();
            }else{
                for(int row=0;row<files->count();++row)setThumbnail(files->item(row));
            }
            if(!anchor)return;
            files->doItemsLayout();
            if(atStart)bar->setValue(0);
            else if(atEnd)bar->setValue(bar->maximum());
            else files->scrollToItem(anchor,QAbstractItemView::PositionAtCenter);
            if(selected)files->scrollToItem(anchor,QAbstractItemView::EnsureVisible);
        });
        thumbSize->setValue(132);
        auto select=[this](QListWidgetItem *item){
            const auto path=stripPath(item);
            if(path.isEmpty())return;
            if(!QFileInfo(path).isFile()){
                attempt([this,item,path]{
                    releaseSelection();
                    QSignalBlocker guard(files);
                    stripTiles.remove(path);
                    delete files->takeItem(files->row(item));
                    if(lazyStrip)stripDelay.start(60);
                    statusBar()->showMessage("Archivo no encontrado, miniatura retirada: "+QFileInfo(path).fileName(),8000);
                });
                return;
            }
            if (path!=current) attempt([this,path]{openImage(path,{},true);});
        };
        auto *loadSelection=&selectionDelay;
        loadSelection->setSingleShot(true);
        loadSelection->setInterval(250);
        connect(files,&QListWidget::itemSelectionChanged,this,[this]{stripChanged();});
        connect(loadSelection,&QTimer::timeout,this,[this,select,loadSelection]{
            if(batchRow>=0 && editor.selecting()){loadSelection->start();return;}
            auto *item=files->currentItem();
            if(!item||!item->isSelected())return;
            if(current!=item->data(Qt::UserRole).toString() || !QFileInfo(current).isFile()){select(item);return;}
            if(!loaded||!pending.isEmpty()||editor.decoding()||rendering||
                    current!=item->data(Qt::UserRole).toString())return;
            // Keep the multi-selection and the decoded plane. Re-render
            // against the sidecar controls in effect when the delay expires.
            logPreview("Vista previa cargada desde caché: "+QFileInfo(current).fileName());
            if(batchRow<0)statusBar()->showMessage("Vista previa en caché: "+QFileInfo(current).fileName(),8000);
            panelRefresh=true;
            refresh(true);
        });
        connect(files,&QListWidget::itemActivated,this,[this,loadSelection,select](QListWidgetItem *item){
            if(readingStrip)return;
            loadSelection->stop();
            select(item);
        });
        files->setContextMenuPolicy(Qt::CustomContextMenu);
        connect(files,&QListWidget::customContextMenuRequested,this,[this](QPoint point){
            if(!readingStrip)attempt([this,point]{thumbnailMenu(point);});
        });
        col->addWidget(files,1);
        return strip;
    }
    void resetViewer(bool keepView=false) {
        originalPending=loaded && compare->isChecked();
        before->setVisible(compare->isChecked());
        legend->setVisible(compare->isChecked());
        before->reset(keepView);
        viewer->reset(keepView);
        colorimetric={};
        clearActiveICC();
    }

    void clearActiveICC(){
        iccFile->setToolTip({});
        iccFile->setText("Imagen seleccionada: ninguna\nNo hay imagen activa para comprobar ICC.");
    }

    bool spacePanActive=false;
    void spacePan(bool on){
        spacePanActive=on;
        viewer->setSpacePan(on);
        before->setSpacePan(on);
    }
    bool eventFilter(QObject *watched,QEvent *event) override {
        if(event->type()==QEvent::Wheel){
            auto *target=qobject_cast<QWidget*>(watched);
            return target && target->window()==this &&
                   ui::scrollFormWheel(target,static_cast<QWheelEvent*>(event));
        }
        if(watched==this && event->type()==QEvent::WindowDeactivate && spacePanActive)spacePan(false);
        if(event->type()!=QEvent::KeyPress && event->type()!=QEvent::KeyRelease)return false;
        auto *key=static_cast<QKeyEvent*>(event);
        if(buildingCache && key->key()==Qt::Key_Escape && key->modifiers()==Qt::NoModifier){
            auto *target=qobject_cast<QWidget*>(watched);
            if(target && target->window()==this){
                if(event->type()==QEvent::KeyPress)stopCache();
                return true;
            }
        }
        if(key->key()!=Qt::Key_Space)return false;
        auto *target=qobject_cast<QWidget*>(watched);
        if(!target||target->window()!=this)return false;
        const bool pressed=key->type()==QEvent::KeyPress;
        // A release can arrive after focus moved to another control.
        if(pressed||!spacePanActive){
            auto *focus=QApplication::focusWidget();
            if(!isActiveWindow()||qobject_cast<QLineEdit*>(focus)||qobject_cast<QTextEdit*>(focus)||
                qobject_cast<QPlainTextEdit*>(focus)||qobject_cast<QAbstractSpinBox*>(focus)||
                qobject_cast<QComboBox*>(focus)||qobject_cast<QAbstractButton*>(focus))return false;
        }
        if(!key->isAutoRepeat())spacePan(pressed);
        return true;
    }

    void toggleCompare() {
        const bool dual=compare->isChecked();
        legend->setVisible(dual);
        before->comparison(dual);
        viewer->comparison(dual);
        before->setVisible(dual);
        originalPending=dual && loaded;
        if(dual && pair->sizes().contains(0))pair->setSizes({500,500});
        if(dual && refineSource())return;
        refresh(true);
        if(loaded && QDir::match(rawFilters,QFileInfo(current).fileName())){
            // The RAW decoder already has the source for this display mode.
            previousStatus=tr("Vista previa en caché:")+" "+QFileInfo(current).fileName();
            statusBar()->showMessage(previousStatus,8000);
        }
        if(loaded && files->currentItem())files->setFocus(Qt::OtherFocusReason);
    }
    void setFocusMode(bool focusMode) {
        if(focusMode){
            auto sizes=split->sizes();
            if(sizes.size()==3 && sizes.first()>0 && sizes.last()>0) sideWidths=sizes;
        }
        left->setVisible(!focusMode);
        right->setVisible(!focusMode);
        focus->setIcon(viewer_icons::icon(1,focusMode));
        const auto hint=focusMode?tr("Restaurar columnas laterales"):tr("Enfocar visor ocultando columnas laterales");
        focus->setToolTip(hint);
        focus->setStatusTip(hint);
        if(!focusMode){
            if(sideWidths.size()==3){
                for(auto &size:sideWidths) size=std::max(40,size);
                split->setSizes(sideWidths);
            }else resetLayout();
        }
    }
    void resetLayout() {
        int w=std::max(1200,int(width()*.98));
        int a=std::max(260,int(w*.16)),b=std::max(300,int(w*.21));
        split->setSizes({a,std::max(520,w-a-b),b});
        int h=std::max(700,int(height()*.85));
        vertical->setSizes({int(h*.76),int(h*.24)});
        const auto half=std::max(600,int(width()*.55))/2;
        pair->setSizes({half,half});
    }
    QPushButton *cancelRawCache=nullptr;
    QPointer<QWidget> cacheFocus;
    QPushButton *cacheDetails=nullptr;
    QStringList cacheErrors;

    void showCacheErrors(){
        if(cacheErrors.isEmpty())return;
        QDialog dialog(this);
        dialog.setObjectName("rawCacheReport");
        dialog.setWindowTitle("Errores de caché RAW 1:1");
        auto *column=new QVBoxLayout(&dialog);
        auto *details=new QPlainTextEdit(&dialog);
        details->setReadOnly(true);
        details->setAccessibleName("Archivos con errores de caché");
        details->setPlainText(cacheErrors.join("\n\n"));
        column->addWidget(details);
        auto *buttons=new QDialogButtonBox(&dialog);
        auto *copy=buttons->addButton("Copiar errores",QDialogButtonBox::ActionRole);
        auto *close=buttons->addButton("Cerrar",QDialogButtonBox::RejectRole);
        connect(copy,&QPushButton::clicked,&dialog,[details]{
            QApplication::clipboard()->setText(details->toPlainText());
        });
        connect(close,&QPushButton::clicked,&dialog,&QDialog::reject);
        column->addWidget(buttons);
        dialog.resize(std::min(740,width()-36),std::min(330,height()-36));
        dialog.exec();
    }

    static QString cacheCounts(int created,int reused,int failed){
        return QString("%1 · %2 · %3")
            .arg(created==1?"1 nueva":QString("%1 nuevas").arg(created),
                 reused==1?"1 reutilizada":QString("%1 reutilizadas").arg(reused),
                 failed==1?"1 error":QString("%1 errores").arg(failed));
    }
    void updateCacheProgress(){
        const auto state=editor.cache_activity();
        const int done=int(state.created+state.reused+state.failed);
        const auto counts=cacheCounts(int(state.created),int(state.reused),int(state.failed));
        progress.status->setText(QString("Caché RAW 1:1 · %1 de %2").arg(done).arg(int(state.total)));
        progress.time->setText("Tiempo: "+ui::Progress::duration(progress.watch.elapsed()*.001));
        progress.bar->setRange(0,int(state.total));
        progress.bar->setValue(done);
        const auto file=text(state.current);
        const auto title=state.stopping?QString("Deteniendo al terminar el archivo actual"):counts;
        const auto description=file.isEmpty()?title:title+" · "+file;
        progress.phase->setText(progress.phase->fontMetrics().elidedText(description,Qt::ElideMiddle,
            std::max(80,progress.phase->contentsRect().width()-4)));
        progress.phase->setToolTip(description);
    }
    void beginCache(bool folderMode){
        if(buildingCache || buildingICC || batchRow>=0 || exporting || !pending.isEmpty() || editor.selecting())
            throw std::runtime_error("Hay otra tarea en curso");
        rust::Vec<rust::String> paths;
        if(folderMode){
            for(int n=0;n<files->count();++n){
                const auto path=files->item(n)->data(Qt::UserRole).toString();
                if(QDir::match(rawFilters,QFileInfo(path).fileName()))paths.push_back(bytes(path));
            }
            if(paths.empty()){
                QMessageBox::information(this,"Info","No hay RAW visibles para precalcular.");
                return;
            }
            const auto question=QString("Se van a precalcular %1 vistas previas RAW en modo 1:1.\n\n"
                "Este proceso puede tardar, pero mejora la respuesta posterior.\nContinuar?").arg(int(paths.size()));
            if(QMessageBox::question(this,"Precálculo de vistas previas",question,
                QMessageBox::Yes|QMessageBox::No,QMessageBox::Yes)!=QMessageBox::Yes)return;
        }else{
            const QString reason=!loaded?QString("Selecciona primero un RAW."):
                !QFileInfo(current).isFile()?QString("No existe el archivo seleccionado."):
                !QDir::match(rawFilters,QFileInfo(current).fileName())?QString("El archivo seleccionado no es RAW."):QString();
            if(!reason.isEmpty()){
                QMessageBox::information(this,"Info",reason);
                return;
            }
        }
        editor.cache_images(std::move(paths));
        cacheErrors.clear();
        if(!cacheDetails->isHidden())statusBar()->removeWidget(cacheDetails);
        buildingCache=true;
        cacheFocus=QApplication::focusWidget();
        centralWidget()->setEnabled(false);
        menuBar()->setEnabled(false);
        progress.completed.invalidate();
        progress.watch.start();
        cancelRawCache->setEnabled(true);
        statusBar()->addPermanentWidget(cancelRawCache);
        cancelRawCache->show();
        cancelRawCache->setFocus(Qt::OtherFocusReason);
        statusBar()->showMessage("Preparando la caché RAW 1:1…");
        updateCacheProgress();
        timer.start();
    }
    void stopCache(){
        if(!buildingCache || !cancelRawCache->isEnabled())return;
        editor.cancel_cache();
        cancelRawCache->setEnabled(false);
        statusBar()->showMessage("Deteniendo la caché. Se conservarán las vistas preparadas.");
        updateCacheProgress();
    }
    void releaseCache(){
        buildingCache=false;
        statusBar()->removeWidget(cancelRawCache);
        centralWidget()->setEnabled(true);
        menuBar()->setEnabled(true);
        progress.phase->setToolTip({});
        progress.idle();
        if(cacheFocus && cacheFocus->isVisible() && cacheFocus->isEnabled())
            cacheFocus->setFocus(Qt::OtherFocusReason);
        cacheFocus.clear();
    }
    void pollCache(){
        QString response;
        try {response=text(editor.finish_job(false));}
        catch(...){releaseCache();throw;}
        if(response.isEmpty()){updateCacheProgress();return;}
        const auto result=QJsonDocument::fromJson(response.toUtf8()).object();
        const auto errors=result["errors"].toArray();
        const int total=result["total"].toInt(),remaining=result["pending"].toInt();
        const auto counts=cacheCounts(result["created"].toInt(),result["reused"].toInt(),errors.size());
        const auto title=remaining?QString("Caché detenida"):
            errors.size()==total?QString("Error de caché"):
            !errors.isEmpty()?QString("Caché con errores"):QString("Caché lista");
        auto summary=title+QString(" · %1 de %2 · ").arg(total-remaining).arg(total)+counts;
        if(remaining)summary+=remaining==1?" · 1 pendiente":QString(" · %1 pendientes").arg(remaining);
        const auto elapsed=ui::Progress::duration(progress.watch.elapsed()*.001);
        releaseCache();
        for(const auto &error:errors){
            cacheErrors.append(error.toString());
            logPreview(error.toString());
        }
        if(!cacheErrors.isEmpty()){
            if(total==1)summary+=" · "+cacheErrors.first().section(": ",1);
            statusBar()->addPermanentWidget(cacheDetails);
            cacheDetails->show();
        }
        logPreview(summary);
        statusBar()->showMessage(summary);
        progress.status->setText(title+QString(" · %1 de %2").arg(total-remaining).arg(total));
        progress.time->setText("Total: "+elapsed);
        progress.phase->setText(counts);
        progress.bar->setRange(0,total);
        progress.bar->setValue(total-remaining);
        progress.completed.start();
    }
    QWidget *viewerToolbar() {
        toolbar->setFrameShape(QFrame::StyledPanel);
        toolbar->setStyleSheet("QFrame {background-color:#202020;border:1px solid #4a4a4a;}"
            "QLabel {color:#d8d8d8;} QToolButton {padding:2px 5px;}");
        auto *row=toolbar->line();
        QFrame *editingDivider=nullptr;
        auto *zoomOut=new QToolButton,*zoomIn=new QToolButton,*actual=new QToolButton,*fit=new QToolButton;
        auto *ccw=new QToolButton,*cw=new QToolButton;
        const char *names[]={"Comparar original / resultado","Enfocar visor","Reducir","Ampliar","Zoom 1:1","Encajar",
            "Girar izquierda","Girar derecha","Seleccionar recorte","Cuentagotas Lab","Nivelar horizontal","Nivelar vertical",
            "Caché 1:1 actual","Caché 1:1 carpeta"};
        QToolButton *actions[]={compare,focus,zoomOut,zoomIn,actual,fit,ccw,cw,new QToolButton,pickerIcon,
                              new QToolButton,new QToolButton,new QToolButton,new QToolButton};
        for(int i=0;i<14;++i) {
            if(i==2 || i==6 || i==8 || i==11){
                auto *line=new QFrame;
                line->setFrameShape(QFrame::VLine);
                line->setStyleSheet("color:#4a4a4a;");
                row->addWidget(line);
                if(i==8)editingDivider=line;
            }
            auto *b=actions[i];
            b->setText(names[i]);
            b->setToolTip(names[i]);
            b->setAccessibleName(names[i]);
            b->setAutoRaise(true);
            b->setFocusPolicy(Qt::TabFocus);
            b->setToolButtonStyle(Qt::ToolButtonIconOnly);
            b->setIconSize(i?QSize(26,22):QSize(42,28));
            b->setFixedHeight(30);
            b->setMinimumWidth(i?34:48);
            if(i==5) b->setIcon(style()->standardIcon(QStyle::SP_TitleBarMaxButton));
            else b->setIcon(viewer_icons::icon(i));
            switch(i){
                case 1: b->setToolTip("Enfocar visor ocultando columnas laterales");break;
                case 8: b->setToolTip("Seleccionar un rectangulo de recorte sobre el visor");break;
                case 9: b->setToolTip("Tomar muestras RGB/Lab y comparar contra las gamas A/B");break;
                case 10: b->setToolTip("Arrastrar una linea sobre una referencia horizontal");break;
                case 11: b->setToolTip("Arrastrar una linea sobre una referencia vertical");break;
                case 12: b->setToolTip("Foto · Preparar la vista 1:1 del RAW actual");break;
                case 13: b->setToolTip("Carpeta · Preparar las vistas 1:1 de todos los RAW visibles");break;
            }
            b->setStatusTip(b->toolTip());
            if(i==8) {
                cropButton=b;
                b->setCheckable(true);
                bind(b,[this]{toggleCrop();});
            }
            if(i==10||i==11)bind(b,[this,i]{tool(i);});
            if(i>=12)bind(b,[this,i]{beginCache(i==13);});
            row->addWidget(b);
        }
        compare->setCheckable(true);
        focus->setCheckable(true);
        bind(compare,[this]{toggleCompare();});
        bind(focus,[this]{setFocusMode(focus->isChecked());});
        before->viewportChanged=viewer->viewportChanged=[this]{attempt([this]{refreshView();});};
        bind(zoomOut,[this]{viewer->steps(-1);viewer->notifyView();});
        bind(zoomIn,[this]{viewer->steps(1);viewer->notifyView();});
        bind(actual,[this]{actualPixels();});
        bind(fit,[this]{fitViewer();});
        bind(ccw,[this]{if(loaded)rotateImage(-90);});
        bind(cw,[this]{if(loaded)rotateImage(90);});
        viewer->selected=[this](int id,QPointF a,QPointF b){attempt([&]{region(id,a,b);});};
        selection->setStyleSheet("font-size:12px;color:#d8d8d8;border:0;");
        selection->setSizePolicy(QSizePolicy::Preferred,QSizePolicy::Preferred);
        row->addWidget(selection,1);
        viewer->scaleText->setAlignment(Qt::AlignCenter);
        viewer->scaleText->setMinimumWidth(52);
        viewer->scaleText->setStyleSheet("font-size:12px;color:#d4d4d4;border:0;");
        row->addWidget(viewer->scaleText);
        viewer->scaleText->show();
        toolbar->finish(selection,viewer->scaleText,editingDivider);
        return toolbar;
    }
    QWidget *centerPane() {
        auto *pane=new QWidget;
        auto *col=ui::column(pane,0,4);
        col->addWidget(viewerToolbar());
        auto *pages=new QVBoxLayout;
        pages->setSpacing(0);
        pages->setContentsMargins(0,0,0,0);
        col->addLayout(pages,1);
        legend->setStyleSheet("background-color:#202020;");
        auto *row=new QHBoxLayout(legend);
        row->setContentsMargins(0,2,0,2);
        row->setSpacing(0);
        row->addStretch();
        for(auto *text:{"Antes","Despues"}) {
            auto *label=new QLabel(text);
            label->setAlignment(Qt::AlignCenter);
            label->setMinimumWidth(72);
            label->setStyleSheet("background-color:#7a7d82;color:#f7f7f7;font-size:11px;font-weight:600;"
                                  "padding:1px 8px;border:1px solid #8f9399;");
            row->addWidget(label);
        }
        row->addStretch();
        pages->addWidget(legend);
        legend->hide();
        pair->setHandleWidth(3);
        pair->setChildrenCollapsible(true);
        pair->setStyleSheet("QSplitter::handle:horizontal{background-color:#1a1a1a;border-left:1px solid #4a4a4a;border-right:1px solid #4a4a4a;}");
        pair->addWidget(before);
        pair->addWidget(viewer);
        before->partner=viewer;
        viewer->partner=before;
        before->hide();
        pages->addWidget(pair,1);
        vertical->setMinimumWidth(420);
        vertical->setHandleWidth(8);
        vertical->addWidget(pane);
        vertical->addWidget(filmstrip());
        vertical->setStretchFactor(0,1);
        vertical->setStretchFactor(1,0);
        return vertical;
    }
    #include "camera.inc"

    bool canActivateProfile(const QString &path) {
        const auto status=text(editor.profile_status(bytes(path)));
        if(status=="expired"){
            QMessageBox::warning(this,"Perfil no activable","El perfil ICC ha caducado.");
            return false;
        }
        if(status!="rejected")return true;
        return QMessageBox::question(this,"Activar perfil rechazado",
            "Este perfil ICC esta marcado como rechazado por QA colorimetrica. "
            "Puede producir dominantes, clipping o conversiones no fiables.\n\n"
            "Solo deberia activarse para diagnostico o comparacion, no para revelado final.\n\n"
            "Quieres activarlo igualmente?\n\n"+path,
            QMessageBox::Yes|QMessageBox::No,QMessageBox::No)==QMessageBox::Yes;
    }

    void activateProfile(const QString &filename){
        const auto path=QFileInfo(filename).absoluteFilePath();
        iccFiles->setCurrentIndex(includeIcc(path));
        existing->click();
        if(existing->isChecked() && iccFiles->currentData()==path)inspectProfile(path);
    }

    void inspectProfile(const QString &path) {
        if(path.isEmpty()) return;
        QFile file(path);
        require(file.open(QIODevice::ReadOnly) && file.size()<=67108864,"No se puede leer el perfil de color");
        auto profile=QColorSpace::fromIccProfile(file.readAll());
        QString label=QFileInfo(path).fileName();
#if QT_VERSION >= QT_VERSION_CHECK(6, 4, 0)
        if(!profile.description().isEmpty()) label=profile.description();
#endif
        iccInfo->setToolTip(label+(profile.isValid() ? " · Perfil RGB reconocido por Qt."
                                                : " · Qt no reconoce este tipo de perfil."));
    }

    #include "profile_controls.inc"
    QWidget *calibration() {
        auto *page=new QWidget;
        auto *col=ui::column(page,8,10);
        auto *box=new ui::ProfileBox("Perfil ICC de la imagen");
        auto *grid=box->grid;
        standard->setChecked(true);
        auto *generate=new QRadioButton("Generar perfil ICC");
        generate->setObjectName("chartMode");
        space->addItems({"sRGB","Adobe RGB","ProPhoto RGB"});
        space->setCurrentIndex(2);
        grid->addWidget(standard,0,0,1,3);
        grid->addWidget(new QLabel("Espacio RGB estandar"),1,0);
        grid->addWidget(space,1,1,1,2);
        grid->addWidget(existing,2,0,1,3);
        grid->addWidget(new QLabel("Perfil de sesion"),3,0);
        grid->addWidget(iccFiles,3,1,1,2);
        iccAvailability->setStyleSheet("font-size:12px;color:#d4d4d4;padding-left:18px;");
        iccStatus->setStyleSheet("font-size:12px;color:#d8d8d8;padding-left:18px;");
        grid->addWidget(iccAvailability,4,0,1,3);
        grid->addWidget(iccStatus,5,0,1,3);
        iccStatus->setEnabled(false);
        grid->addWidget(generate,6,0,1,3);
        auto *decision=ui::note<ui::ProfileNote>("","color:#d8d8d8;background-color:#242424;border-left:3px solid #2f8acb;padding:5px 6px;");
        iccDecision=decision;
        grid->addWidget(decision,7,0,1,3);
        box->finish();
        col->addWidget(box);
        auto *state=new QGroupBox("Estado ICC");
        auto *info=new QVBoxLayout(state);
        iccFile->setStyleSheet("font-size:12px;color:#f0f0f0;background-color:#262626;border:1px solid #505050;border-radius:4px;padding:6px;");
        info->addWidget(iccFile);
        info->addWidget(iccInfo);
        auto *help=new QToolButton;
        help->setText("i");
        help->setFixedSize(22,22);
        help->setStyleSheet("QToolButton {border:1px solid #707070;border-radius:11px;padding:0;font-weight:700;}");
        help->setToolTip("Uso de ICC");
        bind(help,[this]{QMessageBox::information(this,"Uso de ICC","LittleCMS convierte las vistas de la imagen al perfil del monitor o a sRGB. Compruebe Estado ICC. La exportación TIFF usa la receta original, sin la transformación de pantalla. El ICC de imagen se incrusta en el TIFF final.");});
        auto *helpRow=new QWidget;
        auto *helpLayout=new QHBoxLayout(helpRow);
        helpLayout->setContentsMargins(0,0,0,0);helpLayout->setSpacing(4);helpLayout->addStretch(1);helpLayout->addWidget(help);
        info->addWidget(helpRow);
        col->addWidget(state);

        // Report selection and copying do not require ICC generation.
        auto *profilePane=new QWidget;
        auto *results=ui::column(profilePane,8,8);
        auto *cal=new QWidget;
        auto *content=ui::column(cal,0,8);
        auto *group=new ui::ProfileBox("Generar ICC con carta de color");
        auto *form=group->grid;
        auto *folderButton=ui::pathRow(form,0,"Carpeta de referencias colorimétricas",references);
        chartSelection=ui::note<ui::ProfileNote>("Referencias colorimétricas: todas las compatibles de la carpeta indicada","font-size: 12px; color: #d8d8d8;");
        form->addWidget(chartSelection,1,0,1,3);
        auto *catalogue=referenceList;
        catalogue->setToolTip("Referencias incluidas y referencias personalizadas guardadas en la sesión.");
        form->addWidget(new QLabel("Referencia de carta"),2,0);
        form->addWidget(catalogue,2,1,1,2);
        QList<QWidget*> buttons;
        auto *add=ui::push("Importar JSON"), *check=ui::push("Validar");
        buttons.append(add);
        for(auto *title:{"Nueva personalizada","Editar tabla"}){
            auto *action=ui::push(title);
            bool create=QString(title)=="Nueva personalizada";
            action->setObjectName(create?"newReference":"editReference");
            bind(action,[this,create]{editReference(create);});
            buttons.append(action);
        }
        buttons.append(check);
        form->addWidget(new ui::ControlRows(buttons),3,0,1,3);
        const auto builtIn=builtInReference;
        auto *path=referencePath;
        auto *browse=ui::pathRow(form,4,"Referencia carta JSON",path,ui::PathAction::OpenFile);
        auto *description=referenceNote;
        form->addWidget(description,5,0,1,3);
        auto *out=new QLineEdit;
        auto *saveAs=ui::pathRow(form,6,"Perfil ICC de entrada",out,ui::PathAction::SaveFile);
        auto *kind=profileType;
        kind->addItems({"colorchecker24","it8"});
        form->addWidget(new QLabel("Tipo de carta"),7,0);
        form->addWidget(kind,7,1,1,2);
        auto *conf=profileConfidence;
        conf->setRange(0,1);
        conf->setSingleStep(.05);
        conf->setValue(.35);
        form->addWidget(new QLabel("Confianza mínima"),8,0);
        form->addWidget(conf,8,1,1,2);
        profileForm(form,out);
        group->finish();
        // The closed selector can be narrower than a user-supplied name.
        for(auto *combo:{catalogue,iccFiles}){
            auto updateTip=[combo,help=combo->toolTip()](const QString &value){
                const auto name=Qt::convertFromPlainText(value);
                combo->setToolTip(value.isEmpty()?help:name+Qt::convertFromPlainText(help));
            };
            connect(combo,&QComboBox::currentTextChanged,combo,updateTip);
            updateTip(combo->currentText());
        }
        auto *generateICC=ui::push("Generar ICC con carta");
        generateICC->setObjectName("buildICC");
        out->setObjectName("profileOutput");
        connect(generate,&QRadioButton::toggled,this,[this,cal](bool on){
            cal->setEnabled(on);
            if(on){
                viewer->restoreSource();
                if(!updating && !initialFrame)attempt([this]{refineSource();});
            }
            viewer->marking=on;
            viewer->viewport()->update();
        });
        bind(saveAs,[this,out]{
            auto path=QFileDialog::getSaveFileName(this,"Guardar ICC de sesión",activeDirs["profiles"].toString(),"Perfil ICC (*.icc *.icm)");
            if(!path.isEmpty()){
                profileFormat->setCurrentIndex(path.endsWith(".icm",Qt::CaseInsensitive)?1:0);
                out->setText(profileFilename(path));out->setModified(true);
            }
        });
        bind(generateICC,[this,out,path,builtIn,kind]{
            require(loaded && !buildingICC && batchRow<0,"Seleccione una captura RAW de la carta.");
            if(kind->currentIndex()==0&&profileModel->currentData()=="-ax"){
                const auto message=QString("Has elegido XYZ cLUT para ColorChecker 24. ArgyllCMS advierte que XYZ cLUT puede ser menos robusto con conjuntos de parches escasos o irregularmente distribuidos.\n\n")
                    +profileModel->currentData(Qt::ToolTipRole).toString()+"\n\nPara el flujo normal se recomienda Lab cLUT (-al), calidad Medium y -u -R.\n\nQuieres continuar con el modo avanzado?";
                if(QMessageBox::question(this,"Perfil ICC avanzado",message,QMessageBox::Yes|QMessageBox::No,QMessageBox::No)!=QMessageBox::Yes)return;
            }
            auto file=profileFilename(out->text().trimmed());
            auto suffix=profileFormat->currentText();
            if(!out->isModified()&&QFileInfo::exists(file)){
                auto base=QFileInfo(file).absolutePath()+"/"+QFileInfo(file).completeBaseName();
                for(int n=2;QFileInfo::exists(file)||QFileInfo::exists(file.chopped(4)+".mediciones");++n)
                    file=base+QString("_v%1"+suffix).arg(n,3,10,QChar('0'));
                out->setText(file);
            }
            if(file.isEmpty()){
                require(!sessionRoot.isEmpty(),"Elija el nombre de salida del perfil.");
                const auto dir=QDir(activeDirs["profiles"].toString());
                const auto base=QFileInfo(current).completeBaseName();
                file=dir.filePath(base+suffix);
                for(int n=2;QFileInfo::exists(file)||QFileInfo::exists(file.chopped(4)+".mediciones");++n)
                    file=dir.filePath(base+QString("_v%1"+suffix).arg(n,3,10,QChar('0')));
                out->setText(file);
            }
            require(viewer->corners.isEmpty()||viewer->corners.size()==4,"Complete las cuatro esquinas o limpie los puntos para la detección automática.");
            require(selectedCharts.isEmpty() || selectedCharts.contains(current),
                    "Abra una de las referencias colorimétricas seleccionadas.");
            auto options=profileSetup();
            rust::Vec<double> coords;
            for(auto p:viewer->corners){coords.push_back(p.x());coords.push_back(p.y());}
            editor.start_chart(bytes(file),bytes(path->text()==builtIn?QString():path->text()),
                std::move(coords),options,false);
            profileChanged=false;
            buildingICC=true;
            centralWidget()->setEnabled(false);menuBar()->setEnabled(false);
            statusBar()->showMessage("Midiendo los parches y generando el perfil con ArgyllCMS…");
            timer.start();
        });
        content->addWidget(group);
        manualPanel(content,generateICC);
        results->addWidget(cal);
        profileResults(results);
        col->addWidget(profilePane);
        col->addStretch();

        auto refresh=[this]{listReferences();};
        auto validate=[this]{validateReference();};
        auto importFile=[this,path](bool copy){
            auto file=QFileDialog::getOpenFileName(this,"Importar referencia de carta",references->text(),"Referencias JSON (*.json);;Todos (*)");
            if(file.isEmpty())return;
            if(copy){
                auto req=QJsonDocument::fromJson(text(probraw::catalogue(bytes(file))).toUtf8()).object();
                req["name"]=QFileInfo(file).completeBaseName();saveReference(req,true);
            }else {path->setText(file);listReferences();}
        };
        bind(add,[importFile]{importFile(true);});
        bind(browse,[importFile]{importFile(false);});
        bind(check,validate);
        bind(folderButton,[this,refresh]{
            auto dir=QFileDialog::getExistingDirectory(this,"Carpeta de referencias",references->text());
            if(!dir.isEmpty()) {setChartSelection({});references->setText(dir);refresh();}
        });
        connect(path,&QLineEdit::editingFinished,this,validate);
        connect(references,&QLineEdit::editingFinished,this,refresh);
        connect(catalogue,&QComboBox::activated,this,[catalogue,path,builtIn,validate](int index){
            path->setText(index?catalogue->currentData().toString():builtIn);
            validate();
        });
        auto select=[this,cal,generate,refresh]{
            cameraChoice();
            cal->setEnabled(generate->isChecked());
            viewer->marking=generate->isChecked();
            if(viewer->marking)viewer->restoreSource();
            if(generate->isChecked())refresh();
            const auto file=existing->isChecked()?iccFiles->currentData().toString():QString();
            if(!generate->isChecked() && (!existing->isChecked() || !file.isEmpty())) attempt([this,file]{
                try {
                    if(!file.isEmpty()&&!canActivateProfile(file)){
                        restorePhoto();
                        return;
                    }
                    editor.preview_space(bytes(file.isEmpty()?space->currentText():file));
                }
                catch(...){restorePhoto();throw;}
                if(editor.decoding()){
                    switchingICC=true;
                    awaitImage(current);
                }else if(loaded){restorePhoto();restore(editor.settings());autosave.start();}
            });
            cameraChoice();
        };
        for(auto *mode:{standard,existing,generate}) connect(mode,&QRadioButton::clicked,this,select);
        connect(space,&QComboBox::activated,this,select);
        connect(iccFiles,&QComboBox::activated,this,[this,select]{
            if(iccFiles->currentIndex()>0)existing->setChecked(true);
            else standard->setChecked(true);
            select();
            if(existing->isChecked() && iccFiles->currentIndex()>0)
                attempt([this]{inspectProfile(iccFiles->currentData().toString());});
        });
        listReferences();
        select();
        return ui::formScroll(page);
    }

    void readControls(const QJsonObject &saved) {
        QScopedValueRollback<bool> guardPhoto(updating,true);
        setAdjustmentsEnabled(loaded);
        colors.read(saved);
        detail.read(saved);
        decode.read(saved);
    }

    void showDefaults() {
        resettingRecipe=false;
        displayRecipeFile({});
        readRecipeControls();
    }

    void resetRecipe() {
        editor.reset_recipe();
        if(editor.decoding()) {
            resettingRecipe=true;
            awaitImage(current);
        } else {
            showDefaults();
            restore(editor.settings());
            updateEditActions();
            if(loaded)autosave.start();
        }
    }

    QWidget *rightPane() {
        right->setDocumentMode(true);
        right->setMinimumWidth(280);
        right->addTab(calibration(),"Color / calibración");
        auto *color=new QWidget;
        auto *page=ui::column(color);
        auto *box=new QGroupBox("Histograma RGB colorimétrico");
        auto *analysis=ui::column(box,6,4);
        analysis->addWidget(hist,1);
        auto *toggles=new QHBoxLayout;
        toggles->setSpacing(4);
        for(auto *check:{witness,overlay}) {check->setChecked(true);toggles->addWidget(check);}
        toggles->addStretch();
        analysis->addLayout(toggles);
        connect(witness,&QCheckBox::toggled,this,[this](bool checked){hist->witnesses=checked;hist->update();});
        connect(overlay,&QCheckBox::toggled,this,[this](bool checked){viewer->showClipping(checked);before->showClipping(checked);});
        auto *limits=new QHBoxLayout;
        for(auto *limit:{hist->shadows,hist->lights})limit->setStyleSheet("font-size:12px;color:#d4d4d4;");
        limits->addWidget(hist->shadows,1);
        limits->addWidget(hist->lights,1);
        analysis->addLayout(limits);
        page->addWidget(box);
        auto *options=new QWidget;
        auto *layout=ui::column(options);
        colors.build(layout,exposure);
        auto *wb=ui::section(layout,"Revelado base",false);
        auto *channels=new QLabel("&Multiplicadores R, G, B, G");
        channels->setBuddy(balance);
        wb->addWidget(channels);
        balance->setToolTip("Use el punto decimal y separe los canales con comas. Con tres valores se repite el verde.");
        wb->addWidget(balance);
        applyBalance=button("Aplicar balance fijo",[this]{updateBalance();});
        connect(balance,&QLineEdit::returnPressed,applyBalance,&QPushButton::click);
        wb->addWidget(applyBalance);
        wb->addWidget(button("Balance de cámara",[this]{
            editor.set_balance({},true);
            if(editor.decoding())awaitImage(current);
        }));
        auto *base=wb;
        auto *form=new QFormLayout;
        gamma->setRange(.8,4);
        gamma->setSingleStep(.1);
        curve->addItems({"Lineal","sRGB","Gamma"});
        form->addRow("Exposición de receta",exposure);
        form->addRow("Curva tonal",curve);
        form->addRow("Gamma",gamma);
        base->addLayout(form);
        notices->setWordWrap(true);
        notices->setStyleSheet("color:#f1c174");
        base->addWidget(notices);
        for (auto *s:{gamma,exposure}) connect(s,&QDoubleSpinBox::valueChanged,this,[this]{change();});
        for (auto *c:{linear,profiling}) connect(c,&QCheckBox::toggled,this,[this]{change();});
        connect(curve,&QComboBox::currentIndexChanged,this,[this]{change();});
        layout->addStretch();
        page->addWidget(ui::scroll(options),1);
        right->addTab(color,"Color y contraste");
        right->addTab(detail.build(),"Nitidez");
        setupEdge();
        detailDelay.setSingleShot(true);
        connect(&detailDelay,&QTimer::timeout,this,[this]{
            if(!loaded||updating||editor.decoding()||!pending.isEmpty())return;
            for(const auto &b:detail.sliders.values)
                if(b.slider->isSliderDown()){detailDelay.start(180);return;}
            attempt([this]{refreshDetail();});
        });
        for(auto *sliders:{&colors.sliders,&detail.sliders})for(const auto &b:sliders->values){
            bool sharp=sliders==&detail.sliders;
            if(sharp){
                connect(b.slider,&QSlider::sliderPressed,this,[this]{detailMoved=false;});
                connect(b.slider,&QSlider::sliderReleased,this,[this]{
                    if(detailMoved&&loaded&&!updating)detailDelay.start(1800);
                    detailMoved=false;
                });
            }
            connect(b.slider,&QSlider::valueChanged,this,[this,b,sharp](int n){adjust(sharp,b.key,n/b.scale,b.slider->isSliderDown());});
        }
        connect(colors.light,&QComboBox::currentIndexChanged,this,[this](int index){
            if(updating||!loaded||editor.decoding()||index<0)return;
            attempt([&]{editor.select_light(index,panelControls());refreshWhite();});
        });
        auto fine=[this]{
            if(updating||!loaded||editor.decoding())return;
            attempt([&]{
                editor.fine_white(colors.temperature->value(),colors.tint->value(),panelControls());
                autosave.start();
                refreshColor();
            });
        };
        connect(colors.temperature,&QSpinBox::valueChanged,this,fine);
        connect(colors.tint,&QDoubleSpinBox::valueChanged,this,fine);

        auto *output=new QWidget;
        auto *out=ui::column(output);
        auto *raw=ui::section(out,"RAW Global");
        auto *settings=new QGroupBox("Criterios RAW globales");
        auto *container=ui::column(settings,8,8);
        auto *recipeFields=new ui::PathFields;
        auto *fileRow=recipeFields->grid;
        fileRow->setContentsMargins(0,0,0,0);
        fileRow->setSpacing(container->spacing());
        connect(recipePath,&QLineEdit::returnPressed,this,[this]{
            attempt([this]{openRecipe(recipePath->text().trimmed());});
        });
        recipePath->setPlaceholderText("Receta por defecto");
        auto *browse=ui::pathRow(fileRow,0,"Receta YAML/JSON",recipePath,ui::PathAction::OpenFile);
        // The global button style is taller than the embedded clear icon.
        recipePath->setStyleSheet("QLineEdit QToolButton {padding:0;border:0;min-height:0;}");
        recipePath->setAccessibleName("Receta YAML/JSON");
        connect(recipePath,&QLineEdit::textChanged,recipePath,[this](const QString &path){
            recipePath->setToolTip(path.isEmpty()?QString("Receta YAML/JSON"):Qt::convertFromPlainText(path));
        });
        browse->setToolTip("Cargar receta");
        bind(browse,[this]{chooseRecipe();});
        recipeFields->preferredEditWidth=recipePath->fontMetrics().horizontalAdvance(QString(12,'M'));
        recipeFields->finish();
        container->addWidget(recipeFields);
        auto recipeButton=[this](const QString &name,const QString &brief,auto fn){
            auto *b=ui::push<ui::RecipeButton>(name);
            b->setShortText(brief);
            connect(b,&QPushButton::clicked,this,[this,fn]{attempt(fn);});
            return b;
        };
        container->addWidget(new ui::ControlRows({
            recipeButton("Cargar receta","Cargar",[this]{chooseRecipe();}),
            recipeButton("Guardar receta","Guardar",[this]{writeRecipe();}),
            recipeButton("Receta por defecto","Por defecto",[this]{resetRecipe();})
        },container->spacing(),true));
        decode.build(container);
        auto applyRaw=[this]{
            if(updating||editor.decoding())return;
            attempt([this]{
                editor.change_decode(decode.four->isChecked(),decode.edge->value(),decode.suppress->value(),
                                     bytes(decode.black->currentData().toString()),decode.blackValue->value());
                if(editor.decoding())awaitImage(current);
                else if(loaded)autosave.start();
            });
            if(!editor.decoding())restore(editor.settings());
        };
        connect(decode.four,&QCheckBox::toggled,this,applyRaw);
        connect(decode.black,&QComboBox::currentIndexChanged,this,applyRaw);
        for(auto *n:{decode.edge,decode.suppress,decode.blackValue}){
            n->setKeyboardTracking(false);
            connect(n,&QSpinBox::valueChanged,this,[this,n,applyRaw]{
                if(n!=decode.blackValue||decode.black->currentIndex()!=0)applyRaw();
            });
        }
        connect(decode.method,&QComboBox::activated,this,[this](int index){
            attempt([&]{
                editor.set_method(bytes(decode.method->itemData(index).toString()));
                if(editor.decoding())awaitImage(current);
                else {restore(editor.settings());if(loaded)autosave.start();}
            });
            if(!editor.decoding())restore(editor.settings());
        });
        bind(colors.reset,[this]{
            if(viewer->tool==14||viewer->tool==9)viewer->arm(0);
            colors.sampleLabel->setText("Punto neutro: sin muestra");
            sampleLabel->setText("Color Lab: sin muestra");
            editor.reset_color(panelControls());
            refreshWhite();
        });
        bind(colors.resetGrade,[this]{
            if(!loaded||updating||editor.decoding())return;
            editor.reset_grade(panelControls());
            refreshWhite();
        });
        bind(detail.reset,[this]{
            if(!loaded||updating||editor.decoding())return;
            editor.reset_detail(panelControls());
            {
                QScopedValueRollback<bool> guard(updating,true);
                detail.sliders.read(QJsonDocument::fromJson(text(editor.photo_state()).toUtf8()).object()["detail"].toObject());
                detail.profiles.selectSaved({});
            }
            autosave.start();
            refreshDetail();
        });
        bind(colors.sample,[this]{
            if(colors.sample->isChecked()){
                tool(14);
                statusBar()->showMessage("Cuentagotas neutro activo: haz clic en un gris/blanco sin saturar",8000);
            }else{
                viewer->arm(0);
                statusBar()->showMessage("Cuentagotas neutro desactivado",8000);
            }
        });
        bind(colors.editCurve,[this]{editCurve();});
        toneDelay.setSingleShot(true);
        colors.tonePanel.changing=[this](bool range){
            if(!updating && loaded && colors.advanced->isChecked() && !toneDelay.isActive())
                toneDelay.start(range?0:90);
        };
        connect(&toneDelay,&QTimer::timeout,this,[this]{
            if(!loaded || updating || editor.decoding() || !colors.advanced->isChecked()
                || !colors.tonePanel.graph->dragging())return;
            if(rendering){toneDelay.start(16);return;}
            attempt([this]{
                auto state=visualSettings();
                colors.tonePanel.write(state);
                editor.preview_tone(QJsonDocument(state).toJson(QJsonDocument::Compact).toStdString());
                viewPending=false;
                previewingTone=true;
                rendering=true;
                timer.start();
            });
        });
        colors.tonePanel.changed=[this]{
            toneDelay.stop();
            if(!loaded||updating||editor.decoding())return;
            attempt([this]{
                auto state=visualSettings();
                colors.tonePanel.write(state);
                setVisual(state);
            });
        };
        colors.tonePanel.reset=[this](bool tone){
            if(!loaded||updating||editor.decoding())return;
            attempt([this,tone]{
                editor.reset_tone(tone,panelControls());
                {
                    QScopedValueRollback<bool> guard(updating,true);
                    colors.advanced->setChecked(false);
                    colors.tonePanel.read(visualSettings());
                }
                refreshWhite();
            });
        };
        connect(colors.advanced,&QCheckBox::toggled,this,[this](bool enabled){
            if(updating||!loaded)return;
            attempt([&]{auto state=visualSettings();state["tone_curve_enabled"]=enabled;setVisual(state);});
        });
        detail.precision->setChecked(windowSettings.value("preview/precision_detail_1to1",false).toBool());
        connect(detail.precision,&QCheckBox::toggled,this,[this](bool on){
            if(updating)return;
            attempt([&]{
                savePreviewSettings();
                if(on && refineSource())return;
                if(loaded&&!editor.decoding())refreshDetail();
                if(on)statusBar()->showMessage("Vista exacta 1:1 activa para RAW; la imagen ya se carga con detalle real.",8000);
            });
        });
        profileControls(colors.profiles,"color_contrast");
        profileControls(detail.profiles,"detail");
        profileControls(decode.profiles,"raw_export");
        raw->addWidget(settings);

        auto *exportPanel=ui::section(out,"Exportar derivados");
        auto *derivatives=new QWidget;
        auto *inputs=new QVBoxLayout(derivatives);
        auto *locations=new ui::PathFields;
        auto *directories=locations->grid;
        directories->setContentsMargins(0,0,0,0);
        auto *input=ui::pathRow(directories,0,"RAW a revelar (carpeta)",batchInput);
        auto *destination=ui::pathRow(directories,1,"Salida TIFF derivados",batchOutput);
        batchInput->setToolTip("Carpeta de RAW/DNG/TIFF originales que se exportaran en lote");
        batchOutput->setToolTip("Carpeta de salida para TIFF derivados");
        batchOutput->setPlaceholderText("Carpeta de la imagen");
        bind(input,[this]{
            auto dir=QFileDialog::getExistingDirectory(this,"RAW a revelar",folder->toolTip());
            if(dir.isEmpty()) return;
            browseDirectory(dir);
            batchInput->setText(QDir::toNativeSeparators(dir));
        });
        bind(destination,[this]{
            auto dir=QFileDialog::getExistingDirectory(this,"Salida TIFF derivados",batchOutput->text());
            if(!dir.isEmpty()) batchOutput->setText(QDir::toNativeSeparators(dir));
        });
        auto *embed=new QCheckBox("Incrustar/aplicar ICC en TIFF");
        batchAdjust->setToolTip("Incluye color, contraste y nitidez guardados en la imagen o la sesion");
        embed->setChecked(true);
        embed->setEnabled(false);
        embed->setToolTip("Siempre activo: usa el ICC de entrada si la salida es RGB de cámara, o un ICC estándar si la salida es sRGB/Adobe RGB/ProPhoto.");
        batchAdjust->setChecked(true);
        directories->addWidget(embed,2,0,1,3);
        directories->addWidget(batchAdjust,3,0,1,3);
        locations->finish();
        inputs->addWidget(locations);
        QList<QWidget*> batchActions;
        batchActions.append(button("Usar carpeta actual",[this]{
            batchInput->setText(QDir::toNativeSeparators(folder->toolTip()));
        }));
        for(auto title:{"Aplicar a selección","Aplicar a carpeta"}) {
            auto *b=ui::push(title);
            const bool whole=b->text()=="Aplicar a carpeta";
            bind(b,[this,whole]{applyToFiles(whole);});
            batchActions.append(b);
        }
        inputs->addWidget(new ui::ControlRows(batchActions));
        exportLog->setReadOnly(true);
        exportLog->setPlaceholderText("Salida JSON de exportación de derivados");
        inputs->addWidget(exportLog,1);
        exportPanel->addWidget(derivatives);
        out->addStretch();
        right->addTab(ui::formScroll(output),"RAW / exportación");
        // Fusion in older Qt releases reserves less vertical space than the
        // reference style for spin boxes. Include the padding and step buttons.
        for(auto *spin:right->findChildren<QAbstractSpinBox*>())
            spin->setMinimumHeight(spin->fontMetrics().height()+13);
        readControls({});
        right->setTabToolTip(0,"Gestion ICC, perfiles de sesion y perfilado con carta");
        right->setTabToolTip(1,"Exposición de la receta y consulta de ajustes de sesión");
        right->setTabToolTip(2,"Dimensiones del sensor y consulta de nitidez");
        right->setTabToolTip(3,"Criterios RAW, perfiles basicos y exportacion TIFF");
        return right;
    }

    void tick(){
        if(buildingCache)attempt([this]{pollCache();});
        if (!pending.isEmpty()) attempt([this]{finishImage(false);});
        if (rendering) attempt([this]{
            try { paintFrame(false); }
            catch (...) {sourcePainted();clearProvisional();viewPending=false;rendering=false;originalPending=false;progress.rendering(false);throw;}
        });
        finishPngRequest();
        finishTiffRequest();
        if (exporting) attempt([this]{
            exporting=false;
            save->setEnabled(loaded);
            const auto path=text(editor.finish_export(false));
            if (path.isEmpty()) {exporting=true;save->setEnabled(false);}
            else {
                exportLog->appendPlainText(path);
                statusBar()->showMessage("TIFF exportado en "+path);
            }
        });
        if(sampling)attempt([this]{finishSamples(false);});
        if (inspecting>=0) attempt([this]{finishInspection(false);});
        if (inspecting<0 && metadataPending>=0 && pending.isEmpty())
            attempt([this]{readMetadata(metadataPending==5);});
        if(buildingICC) attempt([this]{
            QString response;
            try {response=text(editor.finish_job(false));}
            catch(...){buildingICC=false;centralWidget()->setEnabled(true);menuBar()->setEnabled(true);throw;}
            if(response.isEmpty())return;
            buildingICC=false;centralWidget()->setEnabled(true);menuBar()->setEnabled(true);
            const auto result=QJsonDocument::fromJson(response.toUtf8()).object();
            if(result.contains("detection_json")){
                statusBar()->showMessage("Deteccion manual asociada a carta: "+QFileInfo(current).fileName());
                logPreview("Detección manual guardada: "+result["detection_json"].toString());
                return;
            }
            profileOutput->setPlainText(response);
            auto path=result["output_icc"].toString();
            refreshStats();
            int i=iccFiles->findData(path);
            if(i<0){iccFiles->addItem(QFileInfo(path).fileName(),path);i=iccFiles->count()-1;}
            iccFiles->setCurrentIndex(i);
            existing->click();
            iccInfo->setText(QString("Perfil creado · ΔE00 de entrenamiento medio %1, máximo %2 · Informe en %3")
                .arg(result["mean_delta_e2000"].toDouble(),0,'f',3).arg(result["max_delta_e2000"].toDouble(),0,'f',3)
                .arg(QDir::toNativeSeparators(result["report"].toString())));
            profileSummary->setText(iccInfo->text());
            logPreview(iccInfo->text());
            attempt([&]{showChartReport(result["report"].toString());});
        });
        if(batchRow>=0){
            try{nextRow();}
            catch(const std::exception &e){
                const auto message=QString::fromUtf8(e.what());
                releaseQueue();
                batch.finish(progress,"Error",message);
                logPreview(message);
                statusBar()->showMessage("Error en: "+batch.label,8000);
            }
            return;
        }
        QString task;
        if(buildingCache)return;
        if(buildingICC) task="Generando ICC";
        else if(exporting) task="Exportando TIFF";
        else if(!pending.isEmpty()) task="Cargando imagen";
        else if(inspecting==0 || inspecting==5) task="Leyendo metadatos";
        else if(inspecting>=0) task=inspector->windowTitle();
        else if(rendering) task="Actualizando vista previa";
        else if(sampling)task="Cuentagotas Lab";
        auto name=QFileInfo(pending.isEmpty()?current:pending).fileName();
        batch.track(task,name);
        if(!pending.isEmpty() && progress.load.isValid()){
            progress.updateLoad(name,progress.load.nsecsElapsed()*1.e-9);
        }else if(!progress.showingResult() || buildingICC || batchRow>=0 || exporting || inspecting>=0){
            if(task.isEmpty()) {if(!edgeProgress)progress.idle();timer.stop();}
            else if(!edgeProgress||buildingICC||batchRow>=0||exporting||inspecting>=0){
                edgeProgress=false;
                progress.activity(task,name);
            }
        }

    }

    void fullscreen(){if(isFullScreen()) showNormal();else showFullScreen();}
    bool confirmOutput(const ExportTarget &target,const QString &title,const QString &path){
        if(!target.replaces_file())return true;
        // Confirm only after normalization and checking for protected originals.
        const auto message=QCoreApplication::translate("QFileDialog",
            "%1 already exists.\nDo you want to replace it?").arg(QFileInfo(path).fileName());
        return QMessageBox::question(this,title,message,QMessageBox::Yes|QMessageBox::No,
                                     QMessageBox::No)==QMessageBox::Yes;
    }
    QString requestedPng;
    void finishPngRequest(){
        if(requestedPng.isEmpty() || editor.selecting() || editor.decoding() ||
            !pending.isEmpty() || rendering || previewingTone)return;
        const auto requested=requestedPng;
        requestedPng.clear();
        if(!loaded || requested!=current || initialFrame)return;
        // Leave the render callback before running the file dialog's event loop.
        QTimer::singleShot(0,this,[this,requested]{
            if(isVisible() && current==requested && !editor.selecting() && pending.isEmpty())
                attempt([this]{savePreview();});
        });
    }
    void savePreview() {
        // During thumbnail debounce, current and the pixels still belong to
        // the previous photograph. Wait for the requested selection only.
        if(editor.selecting() || !pending.isEmpty() || rendering || previewingTone){
            requestedPng=editor.selecting() && files->currentItem()
                ? files->currentItem()->data(Qt::UserRole).toString()
                : (pending.isEmpty()?current:pending);
            statusBar()->showMessage(tr("Espere a que se muestre una imagen"),8000);
            return;
        }
        if(refineSource()){requestedPng=current;return;}
        const auto image=viewer->sourceFrame.isNull()?colorimetric:viewer->previewColor;
        if(!loaded || initialFrame || viewer->result().isNull() || image.isNull()){
            QMessageBox::information(this,tr("Info"),tr("No hay vista previa para guardar."));
            return;
        }
        const auto source=current;
        const auto title=tr("Guardar vista previa PNG");
        const auto choice=QFileDialog::getSaveFileName(this,title,text(editor.png_suggestion()),
            "PNG (*.png)",nullptr,QFileDialog::DontConfirmOverwrite);
        if(choice.isEmpty() || source!=current)return;
        try{
            const auto target=editor.png_target(bytes(QDir::toNativeSeparators(choice)));
            const auto path=text(target->output_path());
            if(!confirmOutput(*target,title,path))return;
            const auto data=image.convertToFormat(QImage::Format_RGB888);
            target->save_png(data.width(),data.height(),data.bytesPerLine(),
                rust::Slice<const std::uint8_t>(data.constBits(),data.sizeInBytes()));
            logPreview("Vista previa guardada en: "+path);
            statusBar()->showMessage(tr("Vista previa guardada:")+" "+path,8000);
        }catch(const std::exception &e){
            QMessageBox::critical(this,tr("Error"),QString::fromUtf8(e.what()));
        }
    }
    void toggleCrop() {
        cropAction->setChecked(false);
        cropButton->setChecked(false);
        if(viewer->tool==8)viewer->arm(0);
        else tool(8);
    }

    QJsonObject releaseInfo;
    void buildMenus() {
        auto *file=menuBar()->addMenu("Archivo");
        auto *extra=new QMenu(this);
        menuBar()->setContextMenuPolicy(Qt::CustomContextMenu);
        connect(menuBar(),&QMenuBar::customContextMenuRequested,this,[this,extra](QPoint p){
            extra->popup(menuBar()->mapToGlobal(p));
        });
        auto *options=extra->addMenu("Opciones de la receta");
        auto *recipeTools=new QWidgetAction(options);
        auto *extras=new QWidget;
        auto *recipeMenu=new QVBoxLayout(extras);
        recipe->setWordWrap(true);
        recipe->setTextFormat(Qt::PlainText);
        recipeMenu->addWidget(recipe);
        recipeMenu->addWidget(linear);
        recipeMenu->addWidget(profiling);
        recipeMenu->addWidget(colors.editCurve);
        recipeMenu->addWidget(ui::note("TIFF RGB de 16 bits de la imagen activa con la receta actual, sin conversión ICC de monitor."));
        save->setEnabled(false);
        bind(save,[this]{exportFile();});
        recipeMenu->addWidget(save);
        recipeTools->setDefaultWidget(extras);
        options->addAction(recipeTools);
        menu(file,"Crear sesión...",{},[this]{session.create->click();});
        menu(file,"Abrir sesión...",{},[this]{session.open->click();});
        menu(file,"Guardar sesión",QKeySequence("Ctrl+Shift+S"),[this]{saveSession();});
        file->addSeparator();
        auto *openPhoto=menu(file,"Abrir imagen...",QKeySequence("Ctrl+Alt+O"),[this]{chooseImage();});
        menu(file,"Abrir carpeta...",QKeySequence("Ctrl+O"),[this]{pickDirectory();});
        menu(file,"Guardar vista previa PNG",QKeySequence("Ctrl+S"),[this]{savePreview();});
        auto *exportTiff=menu(file,"Exportar TIFF...",QKeySequence("Ctrl+Alt+S"),[this]{exportFile();});
        auto *apply=menu(file,"Aplicar ajustes a selección",QKeySequence("Ctrl+R"),[this]{
            if(readingStrip){
                if(!replacingStrip && !pending.isEmpty()){
                    auto paths=selectedPaths();
                    if(paths.contains(pending)){
                        applyAfterRead=paths;
                        statusBar()->showMessage(tr("Se aplicarán los ajustes al terminar la lectura."));
                    }
                }
                return;
            }
            applyToFiles(false);
        });
        // The menu bar is disabled during decoding but the strip remains usable.
        apply->setAutoRepeat(false);
        files->addAction(apply);
        file->addSeparator();
        menu(file,"Salir",QKeySequence("Ctrl+Q"),[this]{close();});
        auto *edit=menuBar()->addMenu("Editar");
        undoAction=menu(edit,"Deshacer",QKeySequence("Ctrl+Z"),[this]{history(false);});
        redoAction=menu(edit,"Rehacer",QKeySequence("Ctrl+Y"),[this]{history(true);});
        edit->addSeparator();
        menu(edit,"Eliminar ajustes",{},[this]{
            editor.clear_adjustments();
            restoreEdit("Ajustes eliminados");
        });
        connect(edit,&QMenu::aboutToShow,this,[this]{updateEditActions();});
        updateEditActions();
        auto *cfg=menuBar()->addMenu("Configuracion");
        menu(cfg,"Cargar receta...",{},[this]{chooseRecipe();});
        menu(cfg,"Guardar receta...",{},[this]{writeRecipe();});
        menu(cfg,"Receta por defecto",{},[this]{resetRecipe();});
        cfg->addSeparator();
        menu(cfg,"Configuracion global...",{},[this]{globalOptions();});
        cfg->addSeparator();
        for (int i=0;i<3;++i) {
            QStringList titles{"Sesión","Revelado","Cola"};
            menu(cfg,"Ir a pestaña "+titles[i],{},[this,i]{tabs->setCurrentIndex(i);});
        }
        auto *icc=menuBar()->addMenu("Perfil ICC");
        menu(icc,"Cargar perfil activo...",{},[this]{
            auto path=QFileDialog::getOpenFileName(this,"Selecciona perfil ICC",iccFiles->currentData().toString(),
                                                   "ICC Profiles (*.icc *.icm);;Todos (*)");
            if(!path.isEmpty()) activateProfile(path);
        });
        menu(icc,"Usar perfil generado",{},[this]{
            auto *out=findChild<QLineEdit*>("profileOutput");
            const auto path=profileFilename(out->text().trimmed());
            if(!QFileInfo(path).isFile()){
                QMessageBox::information(this,"Info","El perfil ICC de entrada aún no existe.");
                return;
            }
            activateProfile(path);
        });
        menu(icc,"Comparar reportes QA...",{},[this]{compareReports();});
        auto *image=menuBar()->addMenu("Ajustes de imagen");
        cropAction=menu(image,"Seleccionar recorte",{},[this]{toggleCrop();});
        cropAction->setCheckable(true);
        cropAction->setIcon(viewer_icons::icon(8));
        cropAction->setToolTip(cropButton->toolTip());
        cropAction->setStatusTip(cropButton->toolTip());
        menu(image,"Limpiar recorte",{},[this]{clearGeometry(false);});
        image->addSeparator();
        menu(image,"Nivelar horizontal",{},[this]{tool(10);});
        menu(image,"Nivelar vertical",{},[this]{tool(11);});
        menu(image,"Limpiar nivelado",{},[this]{clearGeometry(true);});
        auto *view=menuBar()->addMenu("Vista");
        auto *dual=menu(view,"Comparar original/resultado",{},[this]{compare->click();});
        dual->setCheckable(true);
        dual->setChecked(compare->isChecked());
        connect(compare,&QToolButton::toggled,dual,&QAction::setChecked);
        menu(view,"Ir a Nitidez",{},[this]{tabs->setCurrentIndex(1);right->setCurrentIndex(2);});
        menu(view,"Pantalla completa",QKeySequence("F11"),[this]{fullscreen();});
        menu(view,"Restablecer distribución",{},[this]{sideWidths.clear();focus->setChecked(false);setFocusMode(false);resetLayout();});
        auto *help=menuBar()->addMenu("Ayuda");
        menu(help,"Diagnóstico herramientas...",{},[this]{inspect(4);});
        menu(help,"Buscar actualizaciones...",{},[this]{
            releaseInfo=distribution::latest(this);
            if(!releaseInfo.isEmpty())distribution::check(this,releaseInfo);
        });
        menu(help,"Acerca de ProbRAW",{},[this]{distribution::about(this,releaseInfo);});

        // Supplementary controls remain available via the menu bar context menu.
        extra->addAction(openPhoto);
        extra->addAction(exportTiff);
        menu(extra,"Añadir selección a la cola",{},[this]{changeQueue("add");});
        extra->addSeparator();
        menu(extra,"Gamut 3D y corte Lab 2D...",{},[this]{compareGamuts();});
        menu(extra,"Perfil de monitor",{},[this]{inspect(2);});
        menu(extra,"Entorno de color",{},[this]{inspect(3);});
        menu(extra,"Mostrar rejilla en el visor",{},[this]{
            require(loaded,"Seleccione primero una imagen");
            chart->setCurrentIndex(profileType->currentIndex()+1);
            const auto size=viewer->result().size();
            viewer->corners=QPolygonF{QPointF(0,0),QPointF(size.width()-1,0),QPointF(size.width()-1,size.height()-1),QPointF(0,size.height()-1)};
            updatePoints();
            statusBar()->showMessage("Rejilla a cuadro completo. Revise los parches o marque las cuatro esquinas en el visor.");
        });
        menu(extra,"Limpiar rejilla",{},[this]{chart->setCurrentIndex(0);viewer->corners.clear();updatePoints();});
        menu(extra,"Color y contraste",{},[this]{tabs->setCurrentIndex(1);right->setCurrentIndex(1);});
        menu(extra,"RAW / exportación",{},[this]{tabs->setCurrentIndex(1);right->setCurrentIndex(3);});
        menu(extra,"Muestras Lab y diferencias de color",{},[this]{sampleList();});
        menu(extra,"Metadatos",QKeySequence("Ctrl+I"),[this]{revealMetadata();});
        menu(extra,"Verificar Proof…",{},[this]{chooseProof();});
        extra->addSeparator();
        auto *increase=menu(extra,"Ampliar",{},[this]{viewer->steps(1);viewer->notifyView();});
        auto *decrease=menu(extra,"Reducir",{},[this]{viewer->steps(-1);viewer->notifyView();});
        increase->setShortcuts({QKeySequence("Ctrl++"),QKeySequence("Ctrl+=")});
        decrease->setShortcut(QKeySequence("Ctrl+-"));
        for(auto *action:{increase,decrease}){
            action->setShortcutContext(Qt::ApplicationShortcut);
            addAction(action);
        }
        menu(extra,"Zoom 1:1",QKeySequence("Ctrl+1"),[this]{actualPixels();});
        menu(extra,"Encajar",QKeySequence("Ctrl+0"),[this]{fitViewer();});
        menu(extra,"Imagen anterior",QKeySequence("Alt+Left"),[this]{adjacent(-1);});
        menu(extra,"Imagen siguiente",QKeySequence("Alt+Right"),[this]{adjacent(1);});
        for(auto *action:extra->actions())if(!action->shortcut().isEmpty())addAction(action);
    }

public:
    Window(Editor &state,const Startup &start,QSettings &settings):editor(state),windowSettings(settings),testing(!start.check.empty()),
        demoRoot(start.layout ? QDir(text(start.image)).absolutePath() : QString()) {
        setWindowTitle("ProbRAW - Ajuste paramétrico RAW");
        resize(1800,1020);
        thumbnails.setMaxThreadCount(2);
        previews.setMaxThreadCount(1);
        auto *root=new QWidget;
        auto *layout=ui::column(root,4,4);
        auto *header=new QHBoxLayout;
        header->setSpacing(6);
        header->addStretch(1);
        header->addWidget(button("Inicio",[this]{browseDirectory(QDir::homePath());}));
        header->addWidget(button("Abrir carpeta...",[this]{pickDirectory();}));
        header->addWidget(button("Recargar",[this]{browseDirectory(folder->toolTip(),true);}));
        header->addWidget(button("Pantalla completa",[this]{fullscreen();}));
        layout->addLayout(header);
        layout->addWidget(progress.build(statusBar()));
        // A permanent widget reserves its minimum height even while hidden.
        // Register each button only while it can be used.
        cancelRawCache=ui::push("Detener caché (Esc)");
        cancelRawCache->setObjectName("cancelRawCache");
        cancelRawCache->setAccessibleName("Detener la preparación de la caché");
        cancelRawCache->setToolTip("Terminar el RAW en curso y conservar las vistas ya preparadas");
        cancelRawCache->setParent(statusBar());
        cancelRawCache->hide();
        bind(cancelRawCache,[this]{stopCache();});
        cacheDetails=ui::push("Ver errores de caché");
        cacheDetails->setObjectName("cacheDetails");
        cacheDetails->setToolTip("Consultar los archivos que fallaron en la última preparación de caché");
        cacheDetails->setParent(statusBar());
        cacheDetails->hide();
        bind(cacheDetails,[this]{showCacheErrors();});
        tabs->addTab(ui::formScroll(session.build()),"1. Sesión");
        split->setHandleWidth(9);
        split->addWidget(leftPane());
        split->addWidget(centerPane());
        split->addWidget(rightPane());
        split->setCollapsible(0,false);
        split->setStretchFactor(0,0);
        split->setStretchFactor(1,1);
        split->setStretchFactor(2,0);
        tabs->addTab(split,"2. Ajustar / Aplicar");
        tabs->addTab(batch.build(),"3. Cola de Revelado");
        tabs->setTabToolTip(0,"Crear, abrir y revisar una sesion de trabajo");
        tabs->setTabToolTip(1,"Seleccionar imagen, ajustar color, ICC, nitidez y exportacion");
        tabs->setTabToolTip(2,"Preparar y ejecutar revelados por lote");
        layout->addWidget(tabs,1);
        setCentralWidget(root);
        buildMenus();
        prepareInspector();
        qApp->installEventFilter(this);
        if(testing){
            const auto home=demoRoot.isEmpty()?QFileInfo(text(start.image)).absolutePath():demoRoot;
            if(!demoRoot.isEmpty())reloadRoots();
            setDirectory(home);
            prepareSession(home);
            resetLayout();
        }else{
            reloadRoots();
            restoreWindowPreferences();
            restoreStartup(QDir::homePath(),start.image.empty());
        }
        autosave.setSingleShot(true);
        autosave.setInterval(350);
        connect(&autosave,&QTimer::timeout,this,[this]{attempt([this]{
            editor.flush_photo();
            if(loaded){
                cameraInfo(QJsonDocument::fromJson(text(editor.photo_state()).toUtf8()).object());
                refreshMarkers(current);
            }
        });});
        timer.setInterval(20);
        connect(&timer,&QTimer::timeout,this,[this]{tick();updateEditActions();});
        restore(editor.settings());
        statusBar()->showMessage("Listo");
    }
    void closeEvent(QCloseEvent *event) override {
        if(buildingCache || buildingICC || batchRow>=0 || exporting || !pending.isEmpty()){
            event->ignore();statusBar()->showMessage("Espere a que termine la tarea antes de cerrar.");return;
        }
        try{editor.flush_photo();} catch(const std::exception &e){
            if(!testing && QMessageBox::warning(this,"Mochila sin guardar",QString::fromUtf8(e.what())+"\n¿Cerrar sin guardar los cambios?",QMessageBox::Yes|QMessageBox::No,QMessageBox::No)!=QMessageBox::Yes){event->ignore();return;}
        }
        if(!testing)saveWindowPreferences();
        QMainWindow::closeEvent(event);
    }
    ~Window() override {
        qApp->removeEventFilter(this);
        thumbnails.clear();
        previews.clear();
        previews.waitForDone();
        thumbnails.waitForDone();
        before->partner=nullptr;
        viewer->partner=nullptr;
    }

    void checkLayout(const QString &sample,const QString &viewport,const QString &out) {
        require(QApplication::platformName()=="offscreen","Solo se admite la plataforma offscreen");
        setAttribute(Qt::WA_DontShowOnScreen);
        auto dim=viewport.split("x");
        require(dim.size()==2,"Dimensión de prueba inválida");
        int w=dim[0].toInt(),h=dim[1].toInt();
        require(w>=1024 && w<=3840 && h>=700 && h<=2160,"Dimensión fuera del intervalo");
        const QDir dir(out);
        resize(w,h);
        require(tabs->currentIndex()==0 && tabs->count()==3,"Debe arrancar en Sesión");
        show();
        auto settle=[](){
            QEventLoop loop;
            QTimer::singleShot(180,&loop,&QEventLoop::quit);
            loop.exec();
        };
        auto snapshot=[&](QString label){
            settle();
            const auto pixmap=grab();
            require(pixmap.save(dir.filePath("native"+label+".png")),"No se pudo guardar la captura");
        };
        QJsonObject geometry;
        auto record=[&](const char *name,QWidget *widget){
            require(widget && widget->isVisible(),"Control fuera de la vista activa");
            const auto point=widget->mapTo(this,QPoint(0,0));
            geometry[name]=QJsonArray{point.x(),point.y(),widget->width(),widget->height()};
        };
        settle(); // Allow the clear-button fade to finish before the first grab.
        snapshot("0");
        record("main_tabs",tabs);
        record("global_progress",progress.bar);
        record("session_name_edit",session.name);
        record("session_root_path",session.root);
        record("session_capture_edit",session.capture);
        record("recent_sessions_combo",session.recent);
        record("session_dir_exports",session.directories[2]);
        tabs->setCurrentIndex(1);
        snapshot("1");
        record("left_tabs",left);
        record("dir_tree",tree);
        record("viewer_splitter",vertical);
        record("viewer_toolbar",toolbar);
        record("image_result_single",viewer);
        record("file_list",files);
        record("right_workflow_tabs",right);
        tabs->setCurrentIndex(2);
        snapshot("2");
        record("queue_table",queue);
        record("monitor_tasks",batch.tasks);
        record("monitor_log",batch.log);
        const QString image=QDir(sample).absoluteFilePath("Originales/Carta.tiff");
        if(QFileInfo::exists(image)){
            openImage(image);
            finishImage(true);
            paintFrame(true);
            require(tabs->currentIndex()==1 && files->count()>0,"La imagen debe abrir en Ajustar / Aplicar");
            // Capture a completed view after the temporary progress panel
            // has reset. The same condition is observed in the reference.
            for(int i=0;i<20 && progress.showingResult();++i)settle();
            require(!progress.showingResult(),"La carga no terminó");
            // The preview timer does not track the independent filmstrip
            // jobs. Capture the final photo, including the first cold load.
            require(thumbnails.waitForDone(30000),"La tira aún tiene tareas pendientes");
            QCoreApplication::sendPostedEvents(this,QEvent::MetaCall);
            bool hasThumbnail=false;
            for(int row=0;row<files->count();++row){
                auto *item=files->item(row);
                if(QFileInfo(item->data(Qt::UserRole).toString())==QFileInfo(image))
                    hasThumbnail=!item->data(Qt::UserRole+1).value<QPixmap>().isNull();
            }
            require(hasThumbnail,"Falta la miniatura de la carta");
            snapshot("3");
            for(int i=1;i<4;++i) {
                right->setCurrentIndex(i);
                snapshot(QString::number(4+i));
                if(i==1) {
                    record("slider_vibrance",right->findChild<QSlider*>("slider_vibrance"));
                    record("slider_brightness",colors.ev);
                } else if(i==2) {
                    record("mtf_graph_tabs",detail.tabs);
                    record("spin_mtf_pixel_pitch_um",detail.pitch);
                    record("slider_sharpen",right->findChild<QSlider*>("slider_sharpen"));
                } else {
                    record("path_recipe",recipePath);
                    record("combo_demosaic",decode.method);
                    record("spin_demosaic_edge_quality",decode.edge);
                }
            }
            QFile dimensions(dir.filePath("native.json"));
            require(dimensions.open(QIODevice::WriteOnly),"No se pudo registrar la distribución");
            dimensions.write(QJsonDocument(geometry).toJson());
            dimensions.close();
            detail.mmX->setValue(7.2);
            detail.mmY->setValue(4.8);
            require(detail.pitch->value()==10.,"Tamaño de píxel del sensor");
            detail.mmX->setValue(0.);
            detail.mmY->setValue(0.);
            require(detail.pitch->value()==0.,"Restablecer tamaño de píxel");
            right->setCurrentIndex(0);
            require(viewer->result().save(dir.filePath("screen.png"),"PNG"),"No se pudo capturar el búfer de pantalla");
            require(colorimetric.save(dir.filePath("srgb.png"),"PNG"),"No se pudo capturar el búfer colorimétrico");
            auto initialWidths=split->sizes();
            auto desired=initialWidths;
            desired[0]+=29;
            desired[1]-=42;
            desired[2]+=13;
            split->setSizes(desired);
            const auto prior=split->sizes(),verticalPrior=vertical->sizes();
            require(detail.recalc->isChecked() && batchAdjust->isChecked(),"Ajustes iniciales de nitidez y exportación");
            require(prior!=initialWidths,"Reparto personalizado");
            focus->click();
            require(!left->isVisible() && !right->isVisible(),"Enfocar visor");
            focus->click();
            require(left->isVisible() && right->isVisible(),"Restaurar columnas");
            require(split->sizes()==prior&&vertical->sizes()==verticalPrior,"Reparto perdido al restaurar columnas");
            split->setSizes(initialWidths);
            right->setCurrentIndex(1);
            const double initialExposure=editor.settings().exposure;
            colors.ev->setValue(-75);
            require(visualSettings()["brightness_ev"].toDouble()==-.75 && editor.settings().exposure==initialExposure,
                    "La exposición de Claro se debe aplicar a la imagen, separada de la receta");
            compare->click();
            paintFrame(true);
            paintFrame(true);
            require(before->isVisible() && viewer->isVisible() && !before->result().isNull() && !viewer->result().isNull(),"Comparación incompleta");
            viewer->realPixels();
            require(qFuzzyCompare(before->displayScale(),1.) && qFuzzyCompare(viewer->displayScale(),1.) &&
                    viewer->scaleText->text()=="100%","Zoom no sincronizado");
            viewer->resetZoom();
            snapshot("4");
            compare->click();
            require(!before->isVisible(),"No se cierra la comparación");
            paintFrame(true);
            const auto source=viewer->result();
            if(std::max(source.width(),source.height())>560 && !viewer->needsSource()){
                viewer->notifyView();
                paintFrame(true);
                const auto proxy=viewer->result();
                require(std::max(proxy.width(),proxy.height())==560,"Vista interactiva sin reducir");
                viewer->arm(15);
                require(viewer->result()==source,"La selección MTF debe usar la imagen completa");
                viewer->arm(0);
                viewer->notifyView();
                paintFrame(true);
                require(viewer->result()==proxy,"Falta la vista reducida antes del zoom");
                actualPixels();
                if(viewPending)paintFrame(true);
                require(hist->pixelCount()==quint64(source.width())*source.height(),"Histograma parcial a 1:1");
                require(viewer->result().size()==source.size() &&
                        qFuzzyCompare(viewer->displayScale(),1.) &&
                        viewer->scaleText->text()=="100%","Un clic en 1:1 debe usar los píxeles de la foto");
            }
        }
        hide();
    }

    void open(const Startup &start) {
        if (start.session) {
            const auto root=text(start.check);
            const bool create=!QFileInfo::exists(QDir(root).filePath("00_configuraciones/session.json"))
                && !QFileInfo::exists(QDir(root).filePath("config/session.json"));
            showSession(text(editor.activate_session(bytes(root),create)),true);
            require(!isVisible() && tabs->count()==3 && tabs->currentIndex()==0 && tabs->widget(2)->isAncestorOf(queue) && session.name->text().size()>0,"Panel de sesión no disponible");
            if(text(start.recipe)=="controls") {
                auto *vibrance=right->findChild<QSlider*>("slider_vibrance");
                auto *amount=right->findChild<QSlider*>("slider_sharpen");
                require(vibrance && !vibrance->isEnabled() && vibrance->value()==-35 &&
                        colors.temperature->value()==6504 && colors.tint->value()==3.5,"Consulta de color");
                require(amount && !amount->isEnabled() && amount->value()==83 &&
                        detail.profiles.list->count()==2 && decode.workers->value()==3,"Consulta de ajustes");
                detail.profiles.list->setCurrentIndex(1);
                require(detail.profiles.name->text()=="Óptica" && editor.settings().exposure==0.5,"Consulta de perfil");
            }
            openImage(text(start.image));
            finishImage(true);
            const int before=queue->rowCount();
            tabs->setCurrentIndex(2);
            batch.add->click();
            batch.add->click();
            require(queue->rowCount()==before+1,"Duplicado en la cola");
            queue->selectRow(before);
            batch.remove->click();
            require(queue->rowCount()==before,"Error de borrado en la cola");
            batch.add->click();
            exposure->setValue(-0.75);
            tabs->setCurrentIndex(0);
            session.save->click();
            showSession(text(editor.activate_session(bytes(root),false)),true);
            require(queue->rowCount()==before+1 && editor.settings().exposure==-0.75,"La sesión no se ha restaurado");
            return;
        }
        openImage(text(start.image),text(start.recipe));
        if (!start.check.empty()) finishImage(true);
    }

    void check(const QString &dir,bool adjustBalance) {
        require(!isVisible() && loaded,"La comprobación necesita una imagen y una ventana oculta");
        if (adjustBalance) {
            balance->setText("1.25, 1, 1.5, 1");
            applyBalance->click();
            if (editor.decoding()) finishImage(true);
            require(text(editor.balance())=="1.25, 1.0, 1.5, 1.0","Balance no aplicado");
        }
        auto capture=[this,&dir](QString filename){
            const QImage image=paintFrame(true);
            QFile output(QDir(dir).filePath(filename));
            require(output.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Error al crear el archivo RGB");
            for(int y=0;y<image.height();++y){
                auto row=reinterpret_cast<const char*>(image.constScanLine(y));
                require(output.write(row,3*image.width())==3*image.width(),"Fila RGB incompleta");
            }
        };
        exposure->setValue(-1.25);
        curve->setCurrentIndex(2);
        gamma->setValue(1.8);
        curve->setCurrentIndex(1);
        restore(editor.undo(false));
        require(editor.settings().curve==2 && editor.settings().gamma==1.8,"Deshacer");
        restore(editor.undo(true));
        require(editor.settings().curve==1 && editor.settings().exposure==-1.25,"Rehacer");
        compare->click();
        capture("original.rgb");
        compare->click();
        capture("ajustada.rgb");
        // Match ImagePanel's exact floating-point operations. At 318/720
        // fit * (1 / fit) is one ULP below 1. No epsilon or pixel tolerance.
        const auto bounds=QSizeF(viewer->result().size());
        const auto fitScale=std::min(viewer->viewport()->width()/bounds.width(),
                                     viewer->viewport()->height()/bounds.height());
        const auto relative=std::clamp(1./fitScale,.05,64.);
        viewer->realPixels();
        require(viewer->transform().m11()==1. && viewer->scaleText->text()=="100%","Escala real");
        viewer->steps(1);
        require(viewer->transform().m11()==fitScale*std::min(64.,relative*1.25) && viewer->scaleText->text()=="125%","Ampliar");
        viewer->resetZoom();
        if (!current.endsWith(".nef",Qt::CaseInsensitive)) {
            require(editor.chart(false).size()==24*8 && editor.chart(true).size()==120*8,"Coordenadas de carta");
            chart->setCurrentIndex(1);
            chart->setCurrentIndex(2);
            chart->setCurrentIndex(0);
        }
        editor.save_recipe(bytes(QDir(dir).filePath("ajustes.json")));
        editor.start_export(bytes(QDir(dir).filePath("resultado.tiff")));
        require(!editor.finish_export(true).empty(),"Exportación TIFF");
        require(!isVisible(),"La ventana no debe mostrarse");
    }

    void checkInspector(const QString &dir) {
        require(!isVisible() && loaded && inspector->isHidden(),"El inspector debe empezar cerrado");
        const auto proofPath=QDir(dir).absoluteFilePath("test.probraw.proof.json");
        auto capture=[this,&dir](const QString &name) {
            finishInspection(true);
            const bool isMetadata=name=="metadata";
            require(isMetadata ? !metadataPayload.isEmpty() && !metadataAll->toPlainText().isEmpty()
                               : !report->toPlainText().isEmpty() && !summary->text().isEmpty(),"Falta el informe");
            QFile output(QDir(dir).filePath(name+".json"));
            require(output.open(QIODevice::WriteOnly|QIODevice::NewOnly),"No se pudo crear el informe");
            const auto data=(isMetadata ? metadataPayload : report->toPlainText()).toUtf8();
            require(output.write(data)==data.size(),"Informe incompleto");
        };
        auto *previousPage=left->currentWidget();
        left->setCurrentWidget(metadataPage);
        capture("metadata");
        left->setCurrentWidget(previousPage);
        inspect(1,proofPath);
        capture("proof");
        const auto original=current;
        next->click();
        finishImage(true);
        require(current!=original && inspector->isHidden(),"La navegación debe descartar informes anteriores");
        inspect(1,proofPath);
        capture("mismatch");
        previous->click();
        finishImage(true);
        require(current==original,"Volver al archivo inicial");
        inspect(2);
        capture("display");
        inspect(3);
        capture("color");
        require(!isVisible(),"Ventana de inspección visible durante la prueba");
    }
};
}  // namespace

// Browser-only decoding. EXIF orientation and a white alpha background
// belong here, never in the linear samples or the developed TIFF.
Frame browser_rgb(rust::Str path) {
    QImageReader reader(text(path));
    reader.setAutoTransform(true);
    const auto size=reader.size();
    if(size.isEmpty()) return {};
    if(qint64(size.width())*size.height()>40000000)
        reader.setScaledSize(size.scaled(220,220,Qt::KeepAspectRatio));
    QImage image=reader.read();
    if(image.isNull()) return {};
    if(image.hasAlphaChannel()){
        QImage opaque(image.size(),QImage::Format_RGB32);
        if(opaque.isNull()) return {};
        opaque.fill(Qt::white);
        QPainter painter(&opaque);
        painter.drawImage(0,0,image);
        painter.end();
        image=std::move(opaque);
    }
    image=image.convertToFormat(QImage::Format_RGB888);
    if(image.isNull()) return {};
    Frame frame{};
    frame.width=image.width();
    frame.height=image.height();
    const auto stride=std::size_t(frame.width)*3;
    frame.rgb.reserve(stride*frame.height);
    for(int y=0;y<image.height();++y){
        const auto *line=image.constScanLine(y);
        for(std::size_t i=0;i<stride;++i) frame.rgb.push_back(line[i]);
    }
    return frame;
}

int32_t run(Editor &editor,const Startup &start,rust::Slice<const uint8_t> icon,rust::Str style) {
    int argc=1;
    char name[]="ProbRAW";
    char *argv[]={name,nullptr};
    QApplication app(argc,argv);
    QApplication::setOrganizationName("ProbRAW");
    QApplication::setApplicationName("ProbRAW");
    const auto settingsPath=preferencesPath();
    if(!settingsPath.isEmpty()) QSettings::setPath(QSettings::IniFormat,QSettings::UserScope,settingsPath);
    ui::palette(app);
    app.setStyleSheet(text(style));
    QPixmap logo;
    logo.loadFromData(icon.data(),uint(icon.size()),"PNG");
    app.setWindowIcon(QIcon(logo));
    if(start.layout) {
        require(app.platformName()=="offscreen","Seleccione QT_QPA_PLATFORM=offscreen");
#ifdef Q_OS_WIN
        for (auto file:{"segoeui","segoeuib","seguisb","segoeuii","consola"})
            QFontDatabase::addApplicationFont(qEnvironmentVariable("WINDIR")+"/Fonts/"+file+".ttf");
        app.setFont(QFont("Segoe UI",9));
#endif
    }
    auto settings=appSettings();
    if(start.check.empty()){
        migrateDisplayDefaults(settings);
        const auto data=desktopPreferences();
        configure(QJsonDocument(data).toJson(QJsonDocument::Compact).toStdString(),"","");
    }
    Window window(editor,start,settings);
    if(start.layout) {
        window.checkLayout(text(start.image),text(start.recipe),text(start.check));
        return 0;
    }

    window.open(start);
    if (!start.check.empty()) {
        require(app.platformName()=="offscreen","Seleccione QT_QPA_PLATFORM=offscreen");
        if (start.session) return 0;
        if (start.inspect) window.checkInspector(text(start.check));
        else window.check(text(start.check),start.balance);
        return 0;
    }
    window.show();
    return app.exec();
}
} // namespace probraw

