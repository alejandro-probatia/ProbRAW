    // Manual zoom is relative to fit. At 1:1 each panel has its own
    // relative multiplier, including when A/B has unequal widths.
    bool actualScale=false;
    double magnification=1.,layoutRatio=1.;
    QPointF offset,alternateOffset;
    bool panning=false,spacePan=false,dragMoved=false;
    QPointF pressPosition,previousPosition;
    ViewLayout layoutState{};
    QRectF drawRect;

    ViewLayout layoutFor(double relative,double degrees,bool actual) const {
        const auto area=QSizeF(viewport()->size());
        const auto size=QTransform().rotate(degrees).mapRect(image->boundingRect()).size();
        return view_layout({area.width(),area.height(),size.width(),size.height(),
                            relative,offset.x(),offset.y(),degrees,actual,viewport()->devicePixelRatioF()});
    }
    void idleCursor(){
        if(panning && (spacePan || layoutState.can_pan))viewport()->setCursor(Qt::ClosedHandCursor);
        else if(spacePan && !image->rgb.isNull())viewport()->setCursor(Qt::OpenHandCursor);
        else if(tool||marking)viewport()->setCursor(Qt::CrossCursor);
        else if(layoutState.can_pan)viewport()->setCursor(Qt::OpenHandCursor);
        else viewport()->unsetCursor();
    }
    void positionImage(){
        if(image->rgb.isNull()){
            layoutState={};
            drawRect={};
            idleCursor();
            return;
        }
        const auto bounds=image->boundingRect();
        const auto area=QSizeF(viewport()->size());
        const auto ratio=viewport()->devicePixelRatioF();
        if(actualScale && ratio!=layoutRatio){
            // Keep the same source point centred when moving to another screen.
            offset*=layoutRatio/ratio;
            alternateOffset*=layoutRatio/ratio;
        }
        layoutRatio=ratio;
        layoutState=layoutFor(magnification,angle,actualScale);
        magnification=layoutState.zoom;
        offset={layoutState.dx,layoutState.dy};
        auto topLeft=QPointF((area.width()-layoutState.width)*.5,
                                    (area.height()-layoutState.height)*.5)+offset;
        // Fractional logical origins can blend neighbouring source pixels.
        // Snap only the display origin at 1:1. Keep the full drag accumulator.
        if(actualScale){
            topLeft=QPointF(std::round(topLeft.x()*ratio),std::round(topLeft.y()*ratio))/ratio;
        }
        drawRect=QRectF(topLeft,QSizeF(layoutState.width,layoutState.height));
        // Bake the subpixel origin into the transform. Qt scroll bars can
        // only represent integer offsets and would shift the sampled pixel.
        auto linear=QTransform().rotate(angle).scale(layoutState.scale,layoutState.scale);
        const auto origin=topLeft-linear.mapRect(bounds).topLeft();
        linear.setMatrix(linear.m11(),linear.m12(),0.,linear.m21(),linear.m22(),0.,
                         origin.x(),origin.y(),1.);
        setSceneRect(bounds);
        setTransform(linear);
        horizontalScrollBar()->setValue(0);
        verticalScrollBar()->setValue(0);
        idleCursor();
        viewport()->update();
    }
    void changeView(double relative,double degrees,bool actual){
        const auto next=layoutFor(relative,degrees,actual);
        if(!image->rgb.isNull() && (next.zoom!=magnification || angle!=degrees)){
            // Keep the image point at the centre fixed through a scale or rotation.
            // Recover the source coordinate first. Multiplying offsets directly
            // changes which row Qt draws at an exact half-pixel origin, e.g. 1:1.
            const auto centre=QPointF(viewport()->width()*.5,viewport()->height()*.5);
            const auto source=QRectF(QPointF(),image->boundingRect().size());
            const auto old=QTransform().rotate(angle);
            const auto point=old.inverted().map((centre-drawRect.topLeft())/
                std::max(1e-6,scaleFactor())+old.mapRect(source).topLeft());
            const auto delta=degrees-angle;
            angle=degrees;
            const auto rotation=QTransform().rotate(angle);
            const auto bounds=rotation.mapRect(source);
            const auto scale=next.scale;
            if(drawRect.contains(centre) && source.contains(point)){
                const auto anchor=(rotation.map(point)-bounds.topLeft())*scale;
                offset=centre-QPointF((viewport()->width()-bounds.width()*scale)*.5,
                                      (viewport()->height()-bounds.height()*scale)*.5)-anchor;
            }
            const auto ratio=actual && actualScale?1.:next.zoom/magnification;
            alternateOffset=QTransform().rotate(delta).map(alternateOffset)*ratio;
        }
        actualScale=actual;
        angle=degrees;
        magnification=next.zoom;
        positionImage();
    }
    void synchronize(double relative,double degrees,bool label,bool actual=false){
        if(partner){
            partner->image->setCrop(image->normalizedCrop,image->pixelCrop);
            partner->clippingLayer.setCrop(image->normalizedCrop,image->pixelCrop);
            partner->changeView(relative,degrees,actual);
            if(label)partner->showDisplayScale();
        }
        changeView(relative,degrees,actual);
        if(label)showDisplayScale();
    }
    void drawPixelGrid(QPainter *p) const {
        if(!layoutState.grid_alpha)return;
        const auto visible=drawRect.intersected(QRectF(viewport()->rect()));
        if(visible.isEmpty())return;
        const auto scale=layoutState.scale;
        const int x0=std::max(0,int(std::floor((visible.left()-drawRect.left())/scale)));
        const int y0=std::max(0,int(std::floor((visible.top()-drawRect.top())/scale)));
        const int x1=std::min(int(image->boundingRect().width()),int(std::ceil((visible.right()-drawRect.left())/scale)));
        const int y1=std::min(int(image->boundingRect().height()),int(std::ceil((visible.bottom()-drawRect.top())/scale)));
        p->save();
        p->resetTransform();
        p->setRenderHint(QPainter::Antialiasing,false);
        p->setPen(QPen(QColor(255,255,255,layoutState.grid_alpha),0));
        for(int x=x0;x<=x1;++x){
            auto px=drawRect.left()+x*scale;
            p->drawLine(QPointF(px,visible.top()),QPointF(px,visible.bottom()));
        }
        for(int y=y0;y<=y1;++y){
            auto py=drawRect.top()+y*scale;
            p->drawLine(QPointF(visible.left(),py),QPointF(visible.right(),py));
        }
        p->restore();
    }
public:
    std::function<void()> viewportChanged;
    void notifyView(){
        if(viewportChanged)viewportChanged();
    }
    bool showsPartialSource() const {
        // Source pixels remaining outside the 32-pixel viewport margin.
        if(comparing || angle!=0. || drawRect.isEmpty())return false;
        const auto limit=33.*layoutState.scale;
        return -drawRect.left()>=limit || -drawRect.top()>=limit ||
            drawRect.right()-viewport()->width()>=limit ||
            drawRect.bottom()-viewport()->height()>=limit;
    }
    QRect previewRegion() const {
        if(!showsPartialSource() || needsSource())return {};
        const auto visible=drawRect.intersected(QRectF(viewport()->rect()));
        if(visible.isEmpty())return {};
        // Use the reference margin on the source grid, not 32 display pixels.
        constexpr int pad=32;
        const double scale=std::max(1e-6,layoutState.scale);
        const int x0=std::max(0,int(std::floor((visible.left()-drawRect.left())/scale))-pad);
        const int y0=std::max(0,int(std::floor((visible.top()-drawRect.top())/scale))-pad);
        const int x1=std::min(image->rgb.width(),int(std::ceil((visible.right()-drawRect.left())/scale))+pad);
        const int y1=std::min(image->rgb.height(),int(std::ceil((visible.bottom()-drawRect.top())/scale))+pad);
        const QRect rect(x0,y0,x1-x0,y1-y0);
        return rect==image->rgb.rect()?QRect():rect;
    }
    void applyRegion(const QPoint &origin,const QImage &patch,const QImage &srgb,QImage &colour){
        const auto rect=QRect(origin,patch.size());
        require(image->rgb.rect().contains(rect),"El detalle sale del visor");
        auto replace=[&](QImage &buffer,const QImage &source){
            require(buffer.format()==QImage::Format_RGB888 && source.format()==QImage::Format_RGB888 &&
                    source.size()==rect.size() && buffer.rect().contains(rect),"Formato de vista parcial incorrecto");
            for(int y=0;y<rect.height();++y)
                std::copy_n(source.constScanLine(y),rect.width()*3,buffer.scanLine(y+origin.y())+origin.x()*3);
        };
        replace(image->rgb,patch);
        image->rotated={};
        image->update(rect);
        if(clippingEnabled && !colour.isNull() && colour.size()==image->rgb.size()){
            replace(colour,srgb);
            updateClipping(colour);
        }
    }
    void setSpacePan(bool on){
        spacePan=on;
        idleCursor();
    }
    void fitPhoto(){synchronize(1.,0.,true);}
    void realPixels(){synchronize(1.,angle,true,true);}
    void resetZoom(){synchronize(1.,angle,true);}
    double displayScale() const {return scaleFactor()*viewport()->devicePixelRatioF();}
    QString scaleAfterRotation(double degrees) const {
        if(actualScale)return QStringLiteral("100%");
        auto rect=QTransform().rotate(degrees).mapRect(image->boundingRect());
        if(rect.isEmpty())return {};
        const auto scale=magnification*viewport()->devicePixelRatioF()*std::min(viewport()->width()/rect.width(),viewport()->height()/rect.height());
        return QString::number(int(std::nearbyint(scale*100)))+"%";
    }
    void showDisplayScale() {
        auto scale=image->rgb.isNull()?magnification:displayScale();
        scaleText->setText(QString::number(int(std::nearbyint(scale*100)))+"%");
    }
    void steps(int direction){synchronize(magnification*std::pow(1.25,direction),angle,true);}
    void resizeEvent(QResizeEvent *event) override {
        QGraphicsView::resizeEvent(event);
        positionImage();
        // Splitter moves, focus mode and A/B change the fit even when the
        // relative zoom does not change. Never report a temporary preview grid.
        if(!image->rgb.isNull() && sourceFrame.isNull())showDisplayScale();
    }
    bool event(QEvent *event) override {
        const auto handled=QGraphicsView::event(event);
#if QT_VERSION >= QT_VERSION_CHECK(6,6,0)
        const bool changed=event->type()==QEvent::DevicePixelRatioChange;
#else
        const bool changed=event->type()==QEvent::ScreenChangeInternal;
#endif
        if(changed && !image->rgb.isNull()){
            positionImage();
            if(sourceFrame.isNull())showDisplayScale();
        }
        return handled;
    }
    void wheelEvent(QWheelEvent *event) override {
        if(image->rgb.isNull()){event->ignore();return;}
        synchronize(magnification*(event->angleDelta().y()>0?1.15:1./1.15),angle,true);
        notifyView();
        event->accept();
    }
