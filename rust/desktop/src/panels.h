// Qt counterparts of the collapsible panels in ui/window/control_panels.py.
// Controls for settings the renderer cannot yet apply are explicitly read-only.
#pragma once

#include "layout.h"
#include "mtf_plot.h"
#include "probraw-desktop/src/main.rs.h"
#include <cmath>

namespace probraw::ui {

inline QVBoxLayout *section(QVBoxLayout *outer,const QString &title,bool expand=true) {
    outer->setSizeConstraint(QLayout::SetMinAndMaxSize);
    auto *frame=new QFrame;
    frame->setFrameShape(QFrame::StyledPanel);
    frame->setSizePolicy(QSizePolicy::Expanding,QSizePolicy::Fixed);
    auto *layout=column(frame,0,0);
    layout->setSizeConstraint(QLayout::SetMinAndMaxSize);
    outer->addWidget(frame);
    auto *b=new QToolButton;
    b->setText(title);
    b->setStyleSheet("QToolButton {text-align:left;font-weight:600;padding:5px 6px;border:0;}");
    b->setCheckable(true);
    b->setChecked(expand);
    b->setToolButtonStyle(Qt::ToolButtonTextBesideIcon);
    b->setSizePolicy(QSizePolicy::Expanding,QSizePolicy::Fixed);
    layout->addWidget(b);
    auto *panel=new QWidget;
    panel->setSizePolicy(QSizePolicy::Expanding,QSizePolicy::Fixed);
    layout->addWidget(panel);
    auto toggle=[b,panel](bool open){
        panel->setVisible(open);
        b->setArrowType(open?Qt::DownArrow:Qt::RightArrow);
    };
    QObject::connect(b,&QToolButton::toggled,panel,toggle);
    toggle(expand);
    auto *body=column(panel,8,6);
    body->setSizeConstraint(QLayout::SetMinAndMaxSize);
    return body;
}

inline QWidget *info(const QString &title,const QString &help,int margin=0) {
    auto *row=new QWidget;
    auto *layout=new QHBoxLayout(row);
    layout->setContentsMargins(0,margin,0,margin);
    layout->addStretch();
    auto *b=new QToolButton;
    b->setAccessibleName(title);
    b->setToolTip(help);
    b->setFixedSize(22,22);
    b->setText("i");
    b->setAutoRaise(true);
    b->setCursor(Qt::PointingHandCursor);
    b->setStyleSheet("QToolButton {min-height:20px;max-height:20px;border:1px solid #707070;border-radius:11px;color:#d0d0d0;background:#2a2a2a;font-weight:700;padding:0;}"
                     "QToolButton:hover {background:#3f3f3f;color:#ffffff;}");
    layout->addWidget(b);
    QObject::connect(b,&QToolButton::clicked,b,[=]{QMessageBox::information(b,title,help);});
    return row;
}

// Keep the normal Qt button style, accelerators, focus chain and signals.
// The style's size hint includes the icon, font, margins and current DPI.
class ControlRows final : public QWidget {
    QList<QWidget*> controls;
    QVBoxLayout *rows;
    QList<int> ends;
    const bool compactLabels;
    bool equalWidths=false;
    void arrange(){
        QVector<int> widths;
        int naturalWidth=0;
        for(auto *b:controls){
            const int hint=b->sizeHint().width();
            if(!widths.isEmpty())naturalWidth+=rows->spacing();
            naturalWidth+=hint;
            widths.append(compactLabels?b->minimumSizeHint().width():hint);
        }
        const bool equal=compactLabels && naturalWidth>width();
        const auto breaks=control_rows({widths.constData(),size_t(widths.size())},width(),rows->spacing());
        const QList<int> next(breaks.begin(),breaks.end());
        if(next==ends && equal==equalWidths)return;
        ends=next;
        equalWidths=equal;
        // The layout items own the sublayouts. Controls remain children of
        // this widget, so a resize never destroys or moves keyboard focus.
        while(auto *line=rows->takeAt(0))delete line;
        int i=0;
        for(const int end:ends){
            auto *line=new QHBoxLayout;
            line->setSpacing(rows->spacing());
            rows->addLayout(line);
            while(i<end)line->addWidget(controls.at(i++),equal?1:0);
        }
        updateGeometry();
    }
protected:
    void resizeEvent(QResizeEvent *event) override {
        QWidget::resizeEvent(event);
        arrange();
    }
    bool event(QEvent *event) override {
        if(event->type()==QEvent::LayoutRequest)arrange();
        return QWidget::event(event);
    }
public:
    explicit ControlRows(const QList<QWidget*> &actions,int gap=6,bool compact=false)
        :controls(actions),rows(column(this,0,gap)),compactLabels(compact){
        setSizePolicy(QSizePolicy::Ignored,QSizePolicy::Fixed);
        arrange();
    }
};

// QLabel's default word wrap leaves a long unbroken basename outside its
// rectangle. Preserve the label text and native rendering for normal values.
// For overlong words use the same document for measurement and drawing.
class ProfileNote final : public QLabel {
    void layoutText(QTextDocument &doc,int width) const {
        doc.setDocumentMargin(0);
        doc.setDefaultFont(font());
        auto option=doc.defaultTextOption();
        option.setWrapMode(QTextOption::WrapAtWordBoundaryOrAnywhere);
        doc.setDefaultTextOption(option);
        doc.setPlainText(text());
        doc.setTextWidth(qMax(1,width));
    }
protected:
    void paintEvent(QPaintEvent *event) override {
        if(width()>=minimumSizeHint().width())return QLabel::paintEvent(event);
        QFrame::paintEvent(event);
        QPainter painter(this);
        QTextDocument doc;
        layoutText(doc,contentsRect().width());
        painter.translate(contentsRect().topLeft());
        QAbstractTextDocumentLayout::PaintContext ctx;
        ctx.palette=palette();
        ctx.palette.setColor(QPalette::Text,palette().color(foregroundRole()));
        doc.documentLayout()->draw(&painter,ctx);
    }
public:
    explicit ProfileNote(const QString &value):QLabel(value){
        setSizePolicy(QSizePolicy::Ignored,QSizePolicy::Preferred);
    }
    int heightForWidth(int w) const override {
        if(w>=minimumSizeHint().width())return QLabel::heightForWidth(w);
        const auto margins=contentsMargins();
        QTextDocument doc;
        layoutText(doc,w-margins.left()-margins.right());
        return qCeil(doc.size().height())+margins.top()+margins.bottom();
    }
};

// Reloading a project or a sidecar only reflects its active profiles.
struct ProfileList {
    QList<QPushButton*> actions;
    QComboBox *list=new QComboBox;
    QLineEdit *name=new QLineEdit;
    QLabel *status=nullptr;
    QString title,active;
    void showActive(const QString &id){
        active=id;
        status->setText(QString("%1: %2 | Activo: %3").arg(title).arg(list->count()-1).arg(id.isEmpty()?"actuales":id));
    }
    QWidget *build(const QString &label,bool responsive=false) {
        title=label;
        auto *box=new QGroupBox("Perfiles guardados");
        auto *grid=new QGridLayout(box);
        status=responsive?note<ProfileNote>(""):note("");
        if(responsive)list->setMinimumWidth(1);
        grid->addWidget(new QLabel("Perfil"),0,0);
        grid->addWidget(list,0,1,1,2);
        name->setText(title);
        name->setPlaceholderText("Nombre del perfil");
        grid->addWidget(new QLabel("Nombre"),1,0);
        grid->addWidget(name,1,1,1,2);
        auto *buttons=new QGridLayout;
        int index=0;
        for(auto text:{"Guardar","Aplicar a controles","Aplicar a seleccion","Copiar de imagen","Pegar a imagen"}) {
            auto *b=push(text);
            actions.push_back(b);
            if(!responsive){
                const int row=index<2?0:index==2?1:2;
                buttons->addWidget(b,row,index==1 || index==4,1,index==2?2:1);
            }
            ++index;
        }
        if(responsive){
            buttons->addWidget(new ControlRows({actions[0],actions[1]}),0,0);
            buttons->addWidget(actions[2],1,0);
            buttons->addWidget(new ControlRows({actions[3],actions[4]}),2,0);
        }
        grid->addLayout(buttons,2,0,1,3);
        grid->addWidget(status,3,0,1,3);
        populate({});
        return box;
    }
    void selectSaved(const QString &id){
        const QSignalBlocker blocker(list);
        list->setCurrentIndex(qMax(0,list->findData(id)));
        showActive(list->currentData().toString());
    }
    void populate(const QJsonArray &items,const QString &id={}) {
        const QSignalBlocker blocker(list);
        list->clear();
        list->addItem("Ajustes actuales");
        for(const auto &entry:items) {
            const auto item=entry.toObject();
            auto id=item["id"].toString();
            if(id.isEmpty())continue;
            list->addItem(item["name"].toString(id),id);
            list->setItemData(list->count()-1,item["manifest_path"].toString(),Qt::UserRole+1);
        }
        selectSaved(id);
    }
};

struct Sliders {
    struct Binding {QString key; QSlider *slider; int initial; double scale;};
    QList<Binding> values;

    QSlider *add(QGridLayout *grid,int row,const QString &name,const QString &key,
                 int lo=-100,int hi=100,int initial=0,double scale=100,
                 int decimals=0,bool sign=true,const QString &unit={},double offset=0.) {
        auto *label=new QLabel;
        auto *slider=new QSlider(Qt::Horizontal);
        slider->setAccessibleName(name);
        slider->setRange(lo,hi);
        auto format=[=](int v){
            auto value=offset+v/std::pow(10.,decimals);
            label->setText(name+": "+(sign && value>=0?"+":"")+QString::number(value,'f',decimals)+unit);
        };
        QObject::connect(slider,&QSlider::valueChanged,label,format);
        slider->setValue(initial);
        format(initial);
        if(!key.isEmpty()) {
            unavailable(slider,"Valor de sesión en modo de consulta. No se aplica al visor ni al TIFF.");
            values.append({key,slider,initial,scale});
        }
        grid->addWidget(label,row,0,1,3);
        grid->addWidget(slider,row+1,0,1,3);
        return slider;
    }
    void read(const QJsonObject &saved) {
        for(const auto &binding:values) {
            auto *s=binding.slider;
            const auto v=saved[binding.key];
            const double value=v.isDouble()?v.toDouble()*binding.scale:binding.initial;
            s->setValue(qRound(qBound(double(s->minimum()),value,double(s->maximum()))));
        }
    }
};

#include "tone.h"

struct ColorControls {
    TonePanel tonePanel;
    QPushButton *reset=push("Restablecer color"),*sample=push("Cuentagotas neutro");
    QPushButton *resetGrade=push("Restablecer gradacion");
    QPushButton *editCurve=push("Editar curva…");
    QSpinBox *temperature=new QSpinBox;
    QDoubleSpinBox *tint=new QDoubleSpinBox;
    QComboBox *light=new QComboBox;
    QLabel *sampleLabel=note("Punto neutro: sin muestra","color:#d4d4d4;");
    QSlider *ev=nullptr;
    QCheckBox *advanced=new QCheckBox("Curva tonal avanzada");
    Sliders sliders;
    ProfileList profiles;
    static QGridLayout *gridFor(QVBoxLayout *outer,const QString &name,bool expand=true) {
        auto *panel=new QWidget;
        section(outer,name,expand)->addWidget(panel);
        return new QGridLayout(panel);
    }
    void build(QVBoxLayout *layout,QDoubleSpinBox *exposure) {
        auto *color=gridFor(layout,"Color");
        for(const auto &name:illuminants())
            light->addItem(QString::fromUtf8(name.data(),qsizetype(name.size())));
        light->setCurrentIndex(1);
        sample->setCheckable(true);
        temperature->setRange(2000,12000);
        temperature->setSingleStep(50);
        temperature->setValue(5003);
        tint->setRange(-100,100);
        tint->setDecimals(1);
        tint->setSingleStep(1.0);

        int row=0;
        for(auto *field:QList<QWidget*>{light,temperature,tint}) {
            const QString title=QStringList{"Iluminante final","Temperatura (K)","Matiz"}[row];
            field->setAccessibleName(title);
            color->addWidget(new QLabel(title),row,0);
            color->addWidget(field,row++,1,1,2);
        }
        auto *neutral=new QHBoxLayout;
        neutral->addWidget(sample);
        neutral->addWidget(sampleLabel,1);
        color->addLayout(neutral,3,0,1,3);
        sliders.add(color,4,"Intensidad","vibrance")->setObjectName("slider_vibrance");
        sliders.add(color,6,"Saturacion","saturation");
        color->addWidget(reset,8,0,1,3);

        auto *tone=gridFor(layout,"Claro");
        ev=sliders.add(tone,0,"Exposicion","brightness_ev",-200,200,0,100,2,true," EV");
        ev->setObjectName("slider_render_brightness");
        exposure->setRange(-8,8);
        exposure->setSingleStep(.1);
        exposure->setSuffix(" EV");
        sliders.add(tone,2,"Contraste","contrast",-100,100,0,100,2);
        sliders.add(tone,4,"Iluminaciones","highlights");
        sliders.add(tone,6,"Sombras","shadows");
        sliders.add(tone,8,"Blancos","whites");
        sliders.add(tone,10,"Negros","blacks");
        sliders.add(tone,12,"Recorte negro","black_point",0,300,0,1000,3,false);
        sliders.add(tone,14,"Recorte blanco","white_point",500,1000,1000,1000,3,false);
        sliders.add(tone,16,"Curva medios","midtone",50,200,100,100,2,false);
        tone->addWidget(advanced,18,0,1,3);
        tonePanel.build(tone);
        tone->addWidget(profiles.build("Color y contraste"),28,0,1,3);
        auto *grade=gridFor(layout,"Gradacion de color",false);
        sliders.add(grade,0,"Medios tono","grade_midtones_hue",0,360,45,1,0,false," deg");
        sliders.add(grade,2,"Medios saturacion","grade_midtones_saturation");
        sliders.add(grade,4,"Sombras tono","grade_shadows_hue",0,360,240,1,0,false," deg");
        sliders.add(grade,6,"Sombras saturacion","grade_shadows_saturation");
        sliders.add(grade,8,"Iluminaciones tono","grade_highlights_hue",0,360,50,1,0,false," deg");
        sliders.add(grade,10,"Iluminaciones saturacion","grade_highlights_saturation");
        sliders.add(grade,12,"Fusion","grade_blending",0,100,50,100,0,false);
        sliders.add(grade,14,"Equilibrio","grade_balance");
        grade->addWidget(resetGrade,16,0,1,3);
    }
    void readWhite(const QJsonObject &saved) {
        QSignalBlocker preset(light),temp(temperature),shade(tint);
        const int chosen=light->findText(saved["illuminant"].toString());
        light->setCurrentIndex(chosen<0?1:chosen);
        tint->setValue(saved["tint"].toDouble());
        temperature->setValue(saved["temperature_kelvin"].toInt(5003));
    }
    void read(const QJsonObject &state) {
        auto saved=state["render"].toObject();
        readWhite(saved);
        advanced->setChecked(saved["tone_curve_enabled"].toBool());
        tonePanel.read(saved);
        sliders.read(saved);
        profiles.populate(state["color_contrast_profiles"].toArray(),state["active_color_contrast_profile_id"].toString());
    }
};

// Measured samples only. The horizontal axis is distance or spatial frequency.
class ComparisonPlot final : public QWidget {
    QString title;
    QJsonObject series,secondary;
    QStringList names;
public:
    void compare(const QJsonObject &a,const QJsonObject &b,const QStringList &labels){
        series=a;secondary=b;names=labels;update();
    }
    void setSeries(const QJsonObject &samples){series=samples;update();}
    explicit ComparisonPlot(const QString &name):title(name) {
        setMinimumHeight(260);
        setSizePolicy(QSizePolicy::Expanding,QSizePolicy::Fixed);
    }
    void paintEvent(QPaintEvent *) override {
        QPainter p(this);
        p.setRenderHint(QPainter::Antialiasing);
        p.fillRect(rect(),QColor("#202020"));
        const auto plot=rect().adjusted(56,22,-18,-44);
        p.fillRect(plot,QColor("#181818"));
        p.setPen(QColor("#d8d8d8"));
        p.drawText(rect().adjusted(8,2,-8,-4),Qt::AlignTop|Qt::AlignLeft,title);
        p.setPen(QColor("#454545"));
        for(int i=0;i<5;i++) {
            const auto x=plot.left()+plot.width()*i/4;
            const auto y=plot.top()+plot.height()*i/4;
            p.drawLine(x,plot.top(),x,plot.bottom());
            p.drawLine(plot.left(),y,plot.right(),y);
        }
        p.setPen(QColor("#a8a8a8"));
        if(series.isEmpty()){
            p.drawText(plot,Qt::AlignCenter|Qt::TextWordWrap,"Selecciona una ROI de borde inclinado");return;
        }
        const auto keys=title=="CA lateral"?QStringList{"red","green","blue"}:QStringList{title.toLower()};
        const auto xkey=title=="MTF"?"frequency":"distance";
        const QList<QJsonObject> curves{series,secondary};
        double lo=0,hi=title=="LSF"?0.001:1.;
        double left=1e30,right=-1e30;
        for(const auto &data:curves) {
            for(auto value:data[xkey].toArray()){
                left=std::min(left,value.toDouble());right=std::max(right,value.toDouble());
            }
            for(const auto &key:keys)for(auto value:data[key].toArray()){
                lo=std::min(lo,value.toDouble());hi=std::max(hi,value.toDouble());
            }
        }
        if(!(right>left))return;
        p.drawText(1,plot.top(),52,16,Qt::AlignRight,QString::number(hi,'g',3));
        p.drawText(1,plot.bottom()-13,52,16,Qt::AlignRight,QString::number(lo,'g',3));
        p.drawText(plot.left(),plot.bottom()+6,plot.width(),22,Qt::AlignCenter,
                   QString("%1   —   %2 %3").arg(left,0,'g',4).arg(right,0,'g',4)
                   .arg(title=="MTF"?"ciclos/px":"px"));
        for(int n=0;n<curves.size();++n){
            auto x=curves[n][xkey].toArray();
            if(x.size()<2)continue;
            if(n<names.size()){
                int start=plot.left()+60+n*(plot.width()-60)/2;
                p.setPen(QPen(QColor(n?"#72caff":"#efba61"),1.7,n?Qt::DashLine:Qt::SolidLine));
                p.drawLine(start,11,start+28,11);
                p.drawText(start+34,16,p.fontMetrics().elidedText(names[n],Qt::ElideMiddle,(plot.width()-60)/2-40));
            }
            for(const auto &key:keys){
                const auto y=curves[n][key].toArray();
                if(x.size()!=y.size())continue;
                QPainterPath line;
                for(int i=0;i<y.size();++i){
                    QPointF point(plot.left()+plot.width()*(x[i].toDouble()-left)/(right-left),
                        plot.bottom()-plot.height()*(y[i].toDouble()-lo)/(hi-lo));
                    if(i)line.lineTo(point);else line.moveTo(point);
                }
                auto color=QColor(key=="red"?"#fc7474":key=="blue"?"#659dff":key=="green"?"#61dc99":n?"#72caff":"#efba61");
                p.setPen(QPen(color,1.7,n?Qt::DashLine:Qt::SolidLine));
                p.drawPath(line);
            }
        }
    }
};

// Preserve the complete name in the button, accessibility tree and tooltip.
// Only the label painted in a tight recipe toolbar is abbreviated.
class RecipeButton final : public QPushButton {
    QString shortText;
public:
    RecipeButton(const QString &label):QPushButton(label){
        setSizePolicy(QSizePolicy::Preferred,QSizePolicy::Fixed);
    }
    void setShortText(const QString &text){shortText=text;}
    QSize minimumSizeHint() const override {
        auto size=sizeHint();
        const auto fm=fontMetrics();
        size.rwidth()-=fm.horizontalAdvance(text())-fm.horizontalAdvance(shortText);
        return size;
    }
protected:
    void paintEvent(QPaintEvent *event) override {
        if(width()>=sizeHint().width())return QPushButton::paintEvent(event);
        QStyleOptionButton opt;
        initStyleOption(&opt);
        opt.text=shortText;
        QStylePainter p(this);
        p.drawControl(QStyle::CE_PushButton,opt);
    }
};

// Keep Qt's original grid on wide panels. On small screens the caption
// goes above its field and the path button stays beside its editor.
template<class Base>
class FieldGrid final : public Base {
    struct Cell {
        QWidget *widget;
        int row, col, span;
        QLabel *title;
        Qt::Alignment alignment;
    };
    QList<Cell> cells;
    int columns=3;
    bool wrapTitles=false, wrapped=false, compact=false;
    void arrange(){
        if(cells.isEmpty())return;
        int labelWidth=0, wordWidth=0, fieldWidth=0;
        for(const auto &cell:cells){
            if(cell.title){
                const auto fm=cell.title->fontMetrics();
                labelWidth=qMax(labelWidth,fm.horizontalAdvance(cell.title->text()));
                if(wrapTitles)for(const auto &word:cell.title->text().split(' '))
                    wordWidth=qMax(wordWidth,fm.horizontalAdvance(word));
            }else if(cell.col==1){
                int need=cell.widget->sizeHint().width();
                if(qobject_cast<QComboBox*>(cell.widget))
                    need=qMin(need,this->fontMetrics().horizontalAdvance(QString(22,'M')));
                if(qobject_cast<QLineEdit*>(cell.widget))
                    need=qMin(need,preferredEditWidth);
                if(cell.span==1){
                    // A path picker is a fixed-size icon. The black level
                    // field also has a numeric control, as wide as five digits.
                    for(const auto &peer:cells)if(peer.row==cell.row && peer.col==2){
                        auto *w=peer.widget;
                        need+=grid->horizontalSpacing()+qBound(w->minimumWidth(),
                                w->sizeHint().width(),w->maximumWidth());
                    }
                }
                fieldWidth=qMax(fieldWidth,need);
            }
        }
        const auto margins=grid->contentsMargins();
        const int available=this->contentsRect().width()-margins.left()-margins.right();
        const int space=available-grid->horizontalSpacing()-fieldWidth;
        const bool wrap=wrapTitles && space<labelWidth && space>=wordWidth;
        const bool stack=!wrap && space<labelWidth;
        // Keep decoder names readable by wrapping the one long caption
        // before moving the whole form to a single column.
        if(wrap || wrapped)for(auto &cell:cells)if(cell.title)
            cell.title->setMaximumWidth(wrap?space:QWIDGETSIZE_MAX);
        if(stack==compact && wrap==wrapped)return;
        compact=stack;
        wrapped=wrap;
        for(auto &cell:cells){
            int row=cell.row, col=cell.col, span=cell.span;
            if(cell.title){
                cell.title->setWordWrap(stack || wrap);
                cell.title->setAlignment(stack?Qt::AlignLeft|Qt::AlignVCenter:cell.alignment);
            }
            if(stack){
                row=2*row+(col>0);
                if(col!=2){
                    span=(col==1 && span==1 && columns==3)?2:columns;
                    col=0;
                }
            }
            grid->removeWidget(cell.widget);
            grid->addWidget(cell.widget,row,col,1,span);
        }
        this->updateGeometry();
    }
protected:
    void resizeEvent(QResizeEvent *event) override {
        Base::resizeEvent(event);
        arrange();
    }
    bool event(QEvent *event) override {
        if(event->type()==QEvent::LayoutRequest)arrange();
        return Base::event(event);
    }
public:
    int preferredEditWidth=QWIDGETSIZE_MAX;
    QGridLayout *grid=new QGridLayout(this);
    template<typename... Args>
    explicit FieldGrid(Args&&... args):Base(std::forward<Args>(args)...){
        this->setSizePolicy(QSizePolicy::Ignored,QSizePolicy::Preferred);
    }
    void finish(bool wrap=false){
        columns=grid->columnCount();
        wrapTitles=wrap;
        for(int i=0;i<grid->count();++i){
            int row,col,rows,span;
            grid->getItemPosition(i,&row,&col,&rows,&span);
            auto *widget=grid->itemAt(i)->widget();
            Q_ASSERT(widget && rows==1);
            auto *label=col==0 && span==1?qobject_cast<QLabel*>(widget):nullptr;
            if(auto *combo=qobject_cast<QComboBox*>(widget)){
                // Allow the closed combo to shrink without changing the
                // preferred column width of the original desktop layout.
                combo->setMinimumWidth(1);
            }
            cells.append(Cell{widget,row,col,span,label,label?label->alignment():Qt::Alignment()});
        }
        arrange();
    }
};

using ProfileBox=FieldGrid<QGroupBox>;
using PathFields=FieldGrid<QWidget>;

// Qt's native checkbox does not wrap. Keep the original label for assistive
// technology and split it at a word boundary only on narrow forms.
class FormCheck final : public QCheckBox {
    const QString full, narrow;
protected:
    void resizeEvent(QResizeEvent *event) override {
        QCheckBox::resizeEvent(event);
        QStyleOptionButton opt;
        initStyleOption(&opt);
        opt.text=full;
        const auto minimum=style()->sizeFromContents(QStyle::CT_CheckBox,&opt,
            fontMetrics().size(Qt::TextShowMnemonic,full),this).width();
        const auto &label=width()<minimum?narrow:full;
        if(text()!=label)setText(label);
    }
public:
    FormCheck(const QString &first,const QString &second):
        QCheckBox(first+" "+second),full(text()),narrow(first+"\n"+second){
        setAccessibleName(full);
        setSizePolicy(QSizePolicy::Ignored,QSizePolicy::Fixed);
    }
};

// Keep the graphs in view while there is room for the lower controls.
// On a short screen, use one continuous scroll area for the entire panel.
class DetailPage final : public QWidget {
    QVBoxLayout *outer=column(this);
    QWidget *header=nullptr, *body=new QWidget;
    QVBoxLayout *content=column(body);
    QScrollArea *area=nullptr;
    bool compact=false;
    void fit() {
        if(!area || !isVisible())return;
        const auto need=header->minimumSizeHint().height()+outer->spacing()+area->minimumSizeHint().height();
        const bool scrollHeader=height()<need;
        if(scrollHeader==compact)return;
        compact=scrollHeader;
        auto *focus=focusWidget();
        const bool restore=focus && header->isAncestorOf(focus) && focus->hasFocus();
        auto *from=compact?outer:content;
        auto *to=compact?content:outer;
        from->removeWidget(header);
        to->insertWidget(0,header);
        header->show();
        if(restore)focus->setFocus(Qt::OtherFocusReason);
        if(focus && focus->hasFocus() && body->isAncestorOf(focus))
            area->ensureWidgetVisible(focus);
    }
protected:
    void resizeEvent(QResizeEvent *event) override {
        QWidget::resizeEvent(event);
        fit();
    }
    bool event(QEvent *event) override {
        const bool handled=QWidget::event(event);
        if(event->type()==QEvent::LayoutRequest || event->type()==QEvent::Show)fit();
        return handled;
    }
public:
    void populate(QWidget *head,QWidget *settings) {
        header=head;
        outer->addWidget(header);
        content->addWidget(settings,1);
        area=ui::formScroll(body);
        outer->addWidget(area,1);
    }
    QSize minimumSizeHint() const override {
        if(!area)return QWidget::minimumSizeHint();
        return QSize(header->minimumSizeHint().width(),area->minimumSizeHint().height());
    }
};

// The original MTF row has seven buttons. Keep full captions for keyboard
// navigation and accessibility. When a full title cannot fit, render a short
// command or an icon in the same button, retaining its focus and check state.
class EdgeButton final : public QPushButton {
    QString caption;
    QIcon symbol;
    static QIcon glyph(bool copy) {
        QPixmap image(36,36);
        image.fill(Qt::transparent);
        image.setDevicePixelRatio(2.);
        QPainter p(&image);
        p.setRenderHint(QPainter::Antialiasing);
        p.setPen(QPen(QColor("#efefef"),1.25,Qt::SolidLine,Qt::RoundCap,Qt::RoundJoin));
        if(copy) {
            p.drawRoundedRect(QRectF(6,5,9,11),1,1);
            p.drawPolyline(QPolygonF{{4,13},{2,13},{2,2},{11,2},{11,3}});
        } else {
            p.drawEllipse(QRectF(2,2,10,10));
            p.drawLine(11,11,16,16);
            p.drawLine(7,5,7,9);
            p.drawLine(5,7,9,7);
        }
        p.end();
        return QIcon(image);
    }
public:
    explicit EdgeButton(const QString &title):QPushButton(title) {
        setSizePolicy(QSizePolicy::Preferred,QSizePolicy::Fixed);
        setStyleSheet("QPushButton {padding-left:3px;padding-right:3px;}"
                      "QPushButton:focus {border-color:#7cc4f4;}");
    }
    void setCompact(int action) {
        switch(action){
            case 0: caption="Borde";break;
            case 2: caption="Auto";break;
            case 3: symbol=glyph(false);break;
            case 4: symbol=glyph(true);break;
            case 5: caption="CSV";break;
            default:
                symbol=icon();
                if(symbol.isNull())caption=text();
                break;
        }
    }
    QSize minimumSizeHint() const override {
        auto size=sizeHint();
        QStyleOptionButton opt;
        initStyleOption(&opt);
        opt.text=caption;
        opt.icon=symbol;
        const auto ink=symbol.isNull()?fontMetrics().size(Qt::TextShowMnemonic,caption):opt.iconSize;
        // A missing theme icon must never leave an empty control.
        if(symbol.isNull() && caption==text())return size;
        size.setWidth(qMax(32,style()->sizeFromContents(QStyle::CT_PushButton,&opt,ink,this).width()));
        return size;
    }
    void paintEvent(QPaintEvent *event) override {
        if(width()>=sizeHint().width())return QPushButton::paintEvent(event);
        QStyleOptionButton opt;
        initStyleOption(&opt);
        opt.text=caption;
        opt.icon=symbol;
        QStylePainter p(this);
        p.drawControl(QStyle::CE_PushButton,opt);
    }
};

// When the MTF header is fixed, these fields have no parent scroll area.
// Keep the same wheel protection as when the header scrolls with the form.
class SensorField final : public QDoubleSpinBox {
public:
    SensorField() { setFocusPolicy(Qt::StrongFocus); }
protected:
    void wheelEvent(QWheelEvent *event) override {
        if(hasFocus() || isAncestorOf(QApplication::focusWidget()))
            QDoubleSpinBox::wheelEvent(event);
        else
            event->ignore();
    }
};

struct DetailControls {
    QTableWidget *metrics=new QTableWidget(0,2);
    QList<EdgePlot*> plots;
    QList<QPushButton*> actions;
    QLabel *diagnostics=note("MTF: selecciona una ROI con un borde inclinado.");
    QCheckBox *recalc=new QCheckBox("Actualizar MTF con los ajustes");
    QPushButton *reset=push("Restablecer nitidez");
    QCheckBox *precision=new QCheckBox("Modo precision 1:1 para nitidez (mas lento)");
    QTabWidget *tabs=new QTabWidget;
    QDoubleSpinBox *mmX=new SensorField,*mmY=new SensorField,*pitch=new SensorField;
    QLabel *source=note("Pitch: pendiente de metadatos");
    QTableWidget *context=new QTableWidget(0,2);
    QComboBox *denoise=new QComboBox,*sharpen=new QComboBox;
    Sliders sliders;
    ProfileList profiles;
    QSize image,sensorSize;
    bool automatic=false,pitchResolved=false;
    static QString sourceName(const QString &origin){
        static const QMap<QString,QString> labels={{"manual_sensor_size","sensor manual"},{"manual_pixel_pitch","manual"},
            {"sensor_width_height","tamaño de sensor"},{"sensor_width","anchura de sensor"},
            {"sensor_height","altura de sensor"},{"focal_plane_resolution","resolución de plano focal"},
            {"35mm_equivalent","equivalencia 35 mm"}};
        return labels.value(origin,origin);
    }
    void usePitch(double value,const QString &origin,bool stored){
        if(!std::isfinite(value) || value<=0. || value>pitch->maximum())return;
        QSignalBlocker guard(pitch);
        pitch->setValue(value);
        pitchOrigin=origin;
        pitchResolved=true;
        automatic=false;
        source->setText((stored?QString("Pitch recuperado de MTF guardada: %1 µm (%2)"):
            QString("Pitch estimado desde metadatos: %1 µm (%2)"))
            .arg(pitch->value(),0,'f',3).arg(sourceName(origin)));
    }
    QString pitchOrigin;
    void updatePitch() {
        const double value=sensorSize.isEmpty()?0.:sensor_pitch(sensorSize.width(),sensorSize.height(),mmX->value(),mmY->value());
        if(value>0. || automatic) {
            QSignalBlocker guard(pitch);
            pitch->setValue(value);
            automatic=value>0.;
            pitchResolved=true;
            pitchOrigin=automatic?"manual_sensor_size":"";
            source->setText(automatic?QString("Pitch calculado desde sensor manual: %1 µm (%2x%3 px)")
                            .arg(value,0,'f',3).arg(sensorSize.width()).arg(sensorSize.height()):"Pitch: sin dato (solo ciclos/píxel)");
        }
    }
    void setImage(const QSize &size,const QSize &full) {
        image=size;
        sensorSize=full;
        pitchResolved=false;
        {QSignalBlocker x(mmX), y(mmY), p(pitch);mmX->setValue(0);mmY->setValue(0);pitch->setValue(0);}
        automatic=false;pitchOrigin.clear();
        source->setText(size.isEmpty()?"Pitch: pendiente de metadatos":"Pitch: no disponible en metadatos");
        context->setRowCount(0);
    }
    QWidget *build() {
        auto *page=new DetailPage;
        auto *head=new QWidget;
        auto *top=column(head);
        tabs->setDocumentMode(true);
        for(auto title:{"ESF","LSF","MTF","CA lateral"}){
            plots.push_back(new EdgePlot(title));tabs->addTab(plots.back(),title);
        }
        for(auto *table:{metrics,context}) {
            table->setHorizontalHeaderLabels({"Dato","Valor"});
            table->setSelectionBehavior(QAbstractItemView::SelectRows);
            table->setAlternatingRowColors(true);
            table->verticalHeader()->hide();
            table->horizontalHeader()->setSectionResizeMode(0,QHeaderView::ResizeToContents);
            table->horizontalHeader()->setStretchLastSection(true);
            table->setEditTriggers(QAbstractItemView::NoEditTriggers);
        }
        tabs->addTab(metrics,"Métricas MTF");
        tabs->addTab(context,"Contexto técnico");
        tabs->setMinimumHeight(320);
        tabs->setMaximumHeight(430);
        top->addWidget(tabs,1);
        for(auto title:{"Seleccionar borde","Actualizar","Nitidez automática","Ampliar","Copiar datos","Exportar CSV","Limpiar"}) {
            auto *b=push<EdgeButton>(title);
            b->setCompact(actions.size());
            if(actions.isEmpty()){
                // The selection toggle is a plain button. A status tip would
                // clear the drag instructions when leaving for the image.
                b->setStatusTip({});
                b->unsetCursor();
            }
            actions.push_back(b);
        }
        top->addWidget(new ControlRows(QList<QWidget*>(actions.begin(),actions.end()),6,true));
        auto *sensor=new QGridLayout;
        recalc->setChecked(true);
        sensor->addWidget(recalc,0,0,1,2);
        int row=1;
        for(auto *field:{mmX,mmY,pitch}) {
            field->setRange(0,field==pitch?50:200);
            field->setDecimals(3);
            field->setSingleStep(.1);
            field->setSpecialValueText("sin dato");
            const auto title=QStringList{"Sensor ancho (mm)","Sensor alto (mm)","Tamaño de píxel (µm)"}[row-1];
            field->setAccessibleName(title);
            sensor->addWidget(new QLabel(title),row,0);
            sensor->addWidget(field,row++,1);
        }
        source->setStyleSheet("font-size:11px;color:#d4d4d4;");
        sensor->addWidget(source,4,0,1,2);
        top->addLayout(sensor);
        for(auto *axis:{mmX,mmY})
            QObject::connect(axis,&QDoubleSpinBox::valueChanged,page,[this]{updatePitch();});
        QObject::connect(pitch,&QDoubleSpinBox::valueChanged,page,[this](double v){
            automatic=false;
            pitchResolved=true;
            pitchOrigin=v>0.?"manual_pixel_pitch":"";
            source->setText(v>0.?"Pitch: manual":"Pitch: sin dato (solo ciclos/píxel)");
        });
        top->addWidget(diagnostics);
        auto *detail=new QWidget;
        auto *grid=new QGridLayout(detail);
        sliders.add(grid,0,"Cantidad de nitidez","sharpen",0,300,0,1,2,false)->setObjectName("slider_sharpen");
        sliders.add(grid,2,"Radio nitidez","radius",1,80,10,1,1,false)->setObjectName("slider_radius");
        sliders.add(grid,4,"Ruido luminancia","noise_luma",0,100,0,1,2,false);
        sliders.add(grid,6,"Ruido color","noise_color",0,100,0,1,2,false);
        sliders.add(grid,8,"CA lateral rojo/cian","ca_red",-100,100,0,1,4,false,{},1.);
        sliders.add(grid,10,"CA lateral azul/amarillo","ca_blue",-100,100,0,1,4,false,{},1.);
        precision->setToolTip("Aplica ajustes de nitidez/ruido/CA sobre fuente a resolucion real durante el arrastre.");
        grid->addWidget(precision,12,0,1,3);
        grid->addWidget(info("Filtros de receta","Los filtros reales de nitidez, ruido y aberración cromática se aplican con los controles superiores. Los campos de receta quedan sólo como metadatos de compatibilidad."),13,0,1,3);
        grid->addWidget(new QLabel("Denoise modo receta"),14,0);
        grid->addWidget(denoise,14,1,1,2);
        grid->addWidget(new QLabel("Sharpen modo receta"),15,0);
        grid->addWidget(sharpen,15,1,1,2);
        grid->addWidget(reset,16,0,1,3);
        grid->addWidget(profiles.build("Nitidez"),17,0,1,3);
        page->populate(head,detail);
        return page;
    }
    void read(const QJsonObject &state) {
        sliders.read(state["detail"].toObject());
        profiles.populate(state["detail_profiles"].toArray(),state["active_detail_profile_id"].toString());
    }
};

inline void recipeFilter(QComboBox *box,const QString &value) {
    if(!box->count())box->addItems({"off","mild","medium","strong"});
    box->setCurrentIndex(qMax(0,box->findText(value)));
    box->setToolTip("Metadato de receta; no modifica píxeles en la GUI.");
    box->setEnabled(false);
}

// A disabled entry can carry a long explanation. The open list retains
// the complete label. Size the closed field for selectable methods.
class MethodBox final : public QComboBox {
    // With a disabled last row, Qt's popup can leave End on the original
    // selection even though End on the closed field skips disabled methods.
    // Move only the highlight here. Return and Escape still belong to Qt.
    void showPopup() override {
        QComboBox::showPopup();
        view()->installEventFilter(this);
    }
    bool eventFilter(QObject *watched,QEvent *event) override {
        if(event->type()==QEvent::KeyPress && watched==view() && view()->isVisible()){
            const auto *key=static_cast<QKeyEvent*>(event);
            const bool end=key->key()==Qt::Key_End;
            if((end || key->key()==Qt::Key_Home) &&
               (key->modifiers()==Qt::NoModifier || key->modifiers()==Qt::KeypadModifier)){
                const int first=end?count()-1:0;
                for(int row=first;row>=0 && row<count();row+=end?-1:1){
                    const auto index=model()->index(row,modelColumn(),rootModelIndex());
                    if(!index.flags().testFlag(Qt::ItemIsEnabled) ||
                       !index.flags().testFlag(Qt::ItemIsSelectable))continue;
                    if(row==first)break;
                    view()->setCurrentIndex(index);
                    event->accept();
                    return true;
                }
            }
        }
        return QComboBox::eventFilter(watched,event);
    }
public:
    QSize sizeHint() const override {
        auto size=QComboBox::sizeHint();
        auto *items=qobject_cast<QStandardItemModel*>(model());
        if(!items || !count())return size;
        int all=0,active=0;
        for(int i=0;i<count();++i){
            const int width=fontMetrics().horizontalAdvance(itemText(i));
            all=qMax(all,width);
            if(items->item(i)->isEnabled())active=qMax(active,width);
        }
        if(active>0)size.rwidth()-=all-active;
        return size;
    }
};

struct RawControls {
    QComboBox *method=new MethodBox,*black=new QComboBox,*compression=new QComboBox;
    QCheckBox *four=new FormCheck("Interpolar verdes","por separado (4 colores)");
    QSpinBox *edge=new QSpinBox,*suppress=new QSpinBox,*blackValue=new QSpinBox,*workers=new QSpinBox;
    ProfileList profiles;
    void build(QVBoxLayout *container) {
        auto *demosaic=new ProfileBox("Desentramado");
        auto *grid=demosaic->grid;
        // The original field spans two of three columns. There is no
        // third control here: keep that proportion with one real gutter.
        grid->setColumnStretch(0,1);
        grid->setColumnStretch(1,2);
        auto *engine=new QComboBox;
        engine->addItem("LibRaw / rawpy");
        engine->setToolTip("LibRaw nativo con los parámetros compatibles con rawpy.");
        engine->setEnabled(false);
        grid->addWidget(new QLabel("Motor RAW"),0,0);
        grid->addWidget(engine,0,1);
        grid->addWidget(new QLabel("Método"),1,0);
        // Size the closed control for actual methods, not a diagnostic
        // from a different decoder. Keep the full selection available.
        QObject::connect(method,&QComboBox::currentTextChanged,method,&QWidget::setToolTip);
        grid->addWidget(method,1,1);
        grid->addWidget(four,2,0,1,2);
        four->setToolTip("Disponible en rawpy para interpolar los dos canales verdes por separado.");
        edge->setRange(0,32);
        suppress->setRange(0,10);
        blackValue->setRange(0,65535);
        workers->setToolTip("0 reparte CPU automaticamente en lote; valores mayores fuerzan hilos por TIFF.");
        compression->setToolTip("La salida sigue siendo TIFF RGB 16-bit. JPEG/LZW/ZSTD pueden requerir codecs adicionales.");
        black->addItem("Metadata","metadata");
        black->addItem("Fijo","fixed");
        black->addItem("White level","white");
        edge->setToolTip("Recorta este numero de pixeles en cada borde tras el demosaico.");
#if defined(Q_OS_WIN)
        const QString backend="ProbRAW";
        suppress->setToolTip("Aplicado por ProbRAW como filtrado mediano de crominancia tras el demosaico.");
#else
        const QString backend="LibRaw/rawpy";
        suppress->setToolTip("Aplicado por LibRaw/rawpy mediante median_filter_passes.");
#endif
        grid->addWidget(new QLabel("Borde"),3,0);
        grid->addWidget(edge,3,1);
        grid->addWidget(new QLabel("Pasos de supresión de falso color"),4,0);
        grid->addWidget(suppress,4,1);
        grid->addWidget(note("Opciones disponibles para el método seleccionado: 4 colores, borde, falso color ("+backend+"). No disponibles en este backend: ninguna.","font-size: 12px; color: #d4d4d4;"),5,0,1,2);
        demosaic->finish(true);
        container->addWidget(demosaic);
        auto *blacks=new ProfileBox("Puntos de negro RAW");
        auto *level=blacks->grid;
        level->addWidget(new QLabel("Modo"),0,0);
        level->addWidget(black,0,1);
        level->addWidget(blackValue,0,2);
        blacks->finish();
        container->addWidget(blacks);
        container->addWidget(info("Lectura RAW","Este panel controla solo la lectura y el destramado del RAW. El ICC de cámara se decide en Color / calibración. La conversión al monitor se aplica solo para visualizar. Exposición, color, contraste, ruido y nitidez pertenecen a sus paneles específicos.",1));
        auto *tiff=new ProfileBox("Exportacion TIFF");
        auto *options=tiff->grid;
        options->addWidget(new QLabel("Compresion"),0,0);
        options->addWidget(compression,0,1);
        workers->setRange(0,64);
        workers->setSpecialValueText("Automático");
        options->addWidget(new QLabel("Hilos compresion"),1,0);
        options->addWidget(workers,1,1);
        options->addWidget(info("Compresión TIFF","ZIP, LZW y ZSTD son compresiones sin perdida. JPEG reduce tamano pero puede alterar pixeles. Automático usa varios nucleos sin saturar el equipo durante lotes.",1),2,0,1,2);
        tiff->finish();
        container->addWidget(tiff);
        container->addWidget(profiles.build("Exportacion RAW",true));
    }
    void read(const QJsonObject &state) {
        auto mode=state["tiff_compression"].toString("none");
        compression->clear();
        compression->addItem("Sin compresion","none");
        compression->addItem("ZIP / Deflate","zip");
        for(const auto &v:QStringList{"lzw","jpeg","zstd"})compression->addItem(v.toUpper(),v);
        compression->setCurrentIndex(std::max(0,compression->findData(mode=="deflate"?"zip":mode)));
        workers->setValue(state["tiff_maxworkers"].toInt());
        profiles.populate(state["raw_export_profiles"].toArray(),state["active_raw_export_profile_id"].toString());
    }
    void recipe(const QJsonObject &data) {
        const auto algorithm=data["demosaic_algorithm"].toString();
        QSignalBlocker guard(method);
        method->clear();
        auto *items=qobject_cast<QStandardItemModel*>(method->model());
        for(const auto &value:probraw::raw_methods()){
            const auto id=QString::fromUtf8(value.id.data(),qsizetype(value.id.size()));
            const auto label=QString::fromUtf8(value.caption.data(),qsizetype(value.caption.size()));
            method->addItem(label,id);
            auto *item=items->item(method->count()-1);
            item->setToolTip(label);
            item->setEnabled(value.available);
        }
        if(method->findData(algorithm)<0) method->addItem(algorithm.toUpper(),algorithm);
        method->setCurrentIndex(method->findData(algorithm));
        method->setToolTip(method->currentText());
        edge->setValue(data["demosaic_edge_quality"].toInt());
        suppress->setValue(data["false_color_suppression_steps"].toInt());
        four->setChecked(data["four_color_rgb"].toBool());
        const auto mode=data["black_level_mode"].toString().trimmed().toLower();
        black->setCurrentIndex(std::max(0,black->findData(mode.section(':',0,0))));
        blackValue->setValue(mode.section(':',1,1).toInt());
    }
};
} // namespace probraw::ui

