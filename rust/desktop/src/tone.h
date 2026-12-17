// Included from panels.h in probraw::ui. Curve samples come from the Rust renderer.
#pragma once

class TonePlot final : public QWidget {
    int drag=-1;
    std::array<uint32_t,256> bins{};
    static QColor color(const QString &key,int alpha){
        QColor c(key=="red"?"#f87171":key=="green"?"#86efac":key=="blue"?"#60a5fa":"#e2e8f0");
        c.setAlpha(alpha);
        return c;
    }
    QPointF handle(const QJsonValue &pair) const {
        const auto xy=pair.toArray();
        return point(lo+xy.at(0).toDouble()*(hi-lo),xy.at(1).toDouble());
    }
    int nearest(const QPointF &pos) const {
        int near=-1;
        double best=14.;
        const auto values=curves[active].toArray();
        for(int i=0;i<values.size();++i){
            const auto distance=QLineF(handle(values[i]),pos).length();
            if(distance<best){best=distance;near=i;}
        }
        return near;
    }
    void moveHandle(const QPointF &where){
        auto points=curves[active].toArray();
        if(drag<1 || drag+1>=points.size())return;
        const auto a=points.at(drag-1).toArray(), b=points.at(drag+1).toArray();
        const double left=a.at(0).toDouble()+.01, right=b.at(0).toDouble()-.01;
        if(left>right || a.at(1).toDouble()>b.at(1).toDouble())return;
        auto r=plot();
        const auto x=std::clamp(((where.x()-r.left())/r.width()-lo)/(hi-lo),left,right);
        const auto y=std::clamp((r.bottom()-where.y())/r.height(),a.at(1).toDouble(),b.at(1).toDouble());
        points[drag]=QJsonArray{x,y};
        curves[active]=points;
        if(changing)changing();
        update();
    }
    void drawBins(QPainter &p,const QRectF &r){
        const int chosen=active=="red"?1:active=="green"?2:active=="blue"?3:0;
        const auto first=bins.begin()+64*chosen;
        const auto peak=*std::max_element(first,chosen?first+64:bins.end());
        if(!peak)return;
        p.setPen(Qt::NoPen);
        const double step=r.width()/64.;
        for(int c=0;c<4;c++){
            if(chosen && chosen!=c)continue;
            const auto key=QStringList{"luminance","red","green","blue"}[c];
            const bool split=!chosen && c!=0 && step>=3;
            const double dx=split?step/3:step;
            const int alpha[]={70,120,115,125};
            p.setBrush(c==0?QColor(120,120,120,70):color(key,chosen?150:alpha[c]));
            for(int i=0;i<64;i++){
                double height=r.height()*(float(bins[64*c+i])/float(peak));
                double left=r.left()+step*i+(split?(c-1)*dx:0.);
                p.drawRect(QRectF(left,r.bottom()-height,dx+(!c||chosen?1.:.8),height));
            }
        }
    }
public:
    double lo=0.,hi=1.;
    QString active="luminance";
    QJsonObject curves;
    std::function<void()> edited,changing;
    bool rangeDragging=false;
    bool dragging() const {return drag>=0 || rangeDragging;}
    TonePlot(){
        setMinimumHeight(320);
        setSizePolicy(QSizePolicy::Expanding,QSizePolicy::Preferred);
        setAccessibleName("Curva tonal avanzada");
        setToolTip("Pulse para añadir un punto. Arrastre para moverlo. Botón derecho para quitarlo.");
    }
    bool hasHeightForWidth() const override{return true;}
    int heightForWidth(int w) const override{return std::clamp(w,300,460);}
    QSize sizeHint() const override{return {340,340};}
    void cancel(){drag=-1;update();}
    void histogram(const rust::Vec<uint32_t> &values){
        bins.fill(0);
        if(values.size()==bins.size())std::copy(values.begin(),values.end(),bins.begin());
        update();
    }
    QRectF plot() const {
        const double size=std::max(20,std::min(width(),height())-24);
        return {(width()-size)*.5,(height()-size)*.5,size,size};
    }
    QPointF point(double x,double y) const {
        const auto r=plot();
        return {r.left()+x*r.width(),r.bottom()-y*r.height()};
    }
    void paintEvent(QPaintEvent *) override {
        QPainter p(this);
        p.setRenderHint(QPainter::Antialiasing,!dragging());
        p.fillRect(rect(),QColor("#2b2b2b"));
        p.fillRect(plot(),QColor("#242424"));
        p.setPen(QPen(QColor("#505050"),1));
        for(int i=0;i<=5;i++){
            const auto r=plot();
            const auto x=r.left()+r.width()*i/5.,y=r.top()+r.height()*i/5.;
            p.drawLine(QPointF(x,r.top()),QPointF(x,r.bottom()));
            p.drawLine(QPointF(r.left(),y),QPointF(r.right(),y));
        }
        drawBins(p,plot());
        p.setPen(QPen(QColor("#8a8a8a"),1,Qt::DashLine));
        p.drawLine(point(0,0),point(1,1));
        p.setPen(QPen(QColor("#bdbdbd"),1,Qt::DotLine));
        for(auto x:{lo,hi})p.drawLine(point(x,0),point(x,1));
        auto samplesFor=[&](const QString &key){
            auto data=QJsonDocument(curves[key].toArray()).toJson(QJsonDocument::Compact);
            return tone_plot(data.toStdString(),lo,hi,dragging());
        };
        auto draw=[&](const auto &samples,QPen pen){
            QPainterPath path(point(0,samples[0]));
            for(size_t i=1;i<samples.size();i++)path.lineTo(point(float(i)/(samples.size()-1),samples[i]));
            p.setPen(pen);
            p.drawPath(path);
        };
        if(!dragging()){
            auto effective=[&](const QString &key){return lo>1e-6 || hi<1.-1e-6 || curves[key].toArray().size()>2;};
            bool chromatic=false;
            for(auto key:{"red","green","blue"})if(effective(key)){
                chromatic=true;
                if(key!=active)draw(samplesFor(key),QPen(color(key,150),1.7));
            }
            if(active!="luminance" && effective("luminance"))
                draw(samplesFor("luminance"),QPen(QColor(230,230,230,130),1.4,Qt::DashLine));
            if(chromatic){
                const auto red=samplesFor("red"),green=samplesFor("green"),blue=samplesFor("blue");
                std::array<float,256> y{};
                for(size_t i=0;i<y.size();++i)y[i]=.2126f*red[i]+.7152f*green[i]+.0722f*blue[i];
                draw(y,QPen(QColor(250,204,21,150),1.5,Qt::DotLine));
            }
        }
        draw(samplesFor(active),QPen(color(active,235),2.6));
        p.setBrush(color(active,235));
        p.setPen(QPen(QColor("#101010"),1));
        const auto list=curves[active].toArray();
        for(int i=0;i<list.size();++i){
            double radius=i==drag?5.:4.;
            p.drawEllipse(handle(list[i]),radius,radius);
        }
    }
    void mousePressEvent(QMouseEvent *e) override {
        const auto pos=e->position();
        const auto near=nearest(pos);
        auto points=curves[active].toArray();
        if(e->button()==Qt::RightButton){
            if(near>0 && near+1<points.size()){
                points.removeAt(near);
                curves[active]=points;
                cancel();
                edited();
            }
            return;
        }
        if(e->button()!=Qt::LeftButton || points.size()<2)return;
        if(near>=0){
            if(near>0 && near+1<points.size())drag=near;
            return;
        }
        const double x=((pos.x()-plot().left())/plot().width()-lo)/(hi-lo);
        if(x<=0. || x>=1.)return;
        int n=1;
        while(n<points.size() && points.at(n).toArray().at(0).toDouble()<x)++n;
        if(n==points.size() || points.at(n).toArray().at(0).toDouble()-points.at(n-1).toArray().at(0).toDouble()<.02)return;
        drag=n;
        points.insert(n,QJsonArray{x,0.});
        curves[active]=points;
        moveHandle(pos);
    }
    void mouseMoveEvent(QMouseEvent *e) override {if(drag>=0)moveHandle(e->position());}
    void mouseReleaseEvent(QMouseEvent *e) override {
        if(drag<0 || e->button()!=Qt::LeftButton)return;
        cancel();
        edited();
    }
};

struct TonePanel {
    TonePlot *graph=new TonePlot;
    QComboBox *channel=new QComboBox,*preset=new QComboBox;
    QSlider *black=nullptr,*white=nullptr;
    QPushButton *resetCurve=push("Restablecer curva"), *resetTone=push("Restablecer tono");
    QJsonObject presets,shapes;
    std::function<void()> changed;
    std::function<void(bool)> changing;
    std::function<void(bool)> reset;
    bool restoring=false;

    void refresh(){
        QSignalBlocker guard(preset);
        graph->active=channel->currentData().toString();
        int n=preset->findData(presets[graph->active].toString());
        preset->setCurrentIndex(n<0?preset->findData("custom"):n);
        graph->lo=black->value()/1000.;
        graph->hi=white->value()/1000.;
        graph->cancel();
    }
    void read(const QJsonObject &state){
        QScopedValueRollback<bool> guard(restoring,true);
        const auto key=state["tone_curve_channel"].toString("luminance");
        channel->setCurrentIndex(std::max(0,channel->findData(key)));
        black->setValue(qRound(std::clamp(state["tone_curve_black_point"].toDouble(),0.,.95)*1000.));
        white->setValue(std::max(black->value()+10,qRound(std::clamp(state["tone_curve_white_point"].toDouble(1.),.05,1.)*1000.)));
        graph->curves=state["tone_curve_channel_points"].toObject();
        presets=state["tone_curve_channel_presets"].toObject();
        for(auto name:{"luminance","red","green","blue"}){
            auto points=graph->curves[name].toArray();
            if(points.isEmpty() && QString(name)=="luminance")points=state["tone_curve_points"].toArray();
            auto id=presets[name].toString();
            if(id.isEmpty() && name==key)id=state["tone_curve_preset"].toString();
            // Reading an absent preset must not create an empty preset in the catalogue.
            const auto shape=shapes.value(id).toArray();
            const auto line=shapes.value("linear").toArray();
            if(points.size()<2)points=shape.isEmpty()?line:shape;
            if(id!="custom" && shape!=points)id=points==line?"linear":"custom";
            graph->curves[name]=points;
            presets[name]=id;
        }
        refresh();
    }
    void write(QJsonObject &state) const {
        state["tone_curve_channel_points"]=graph->curves;
        state["tone_curve_points"]=graph->curves["luminance"];
        state["tone_curve_channel"]=graph->active;
        state["tone_curve_channel_presets"]=presets;
        state["tone_curve_preset"]=presets[graph->active];
        state["tone_curve_black_point"]=graph->lo;
        state["tone_curve_white_point"]=graph->hi;
    }
    void enabled(bool on){
        for(auto *w:QList<QWidget*>{black,white,channel,preset,resetCurve,resetTone,graph})w->setEnabled(on);
        if(!on)graph->cancel();
    }
    void build(QGridLayout *grid){
        channel->addItem("Luminosidad","luminance");
        channel->addItem("Rojo","red");
        channel->addItem("Verde","green");
        channel->addItem("Azul","blue");
        auto add=[this](QString title,QString key,QJsonArray points){
            preset->addItem(title,key);
            shapes[key]=points;
        };
        add("Lineal","linear",{QJsonArray{0,0},QJsonArray{1,1}});
        add("Contraste suave","soft_contrast",{QJsonArray{0,0},QJsonArray{.24,.18},QJsonArray{.5,.5},QJsonArray{.76,.84},QJsonArray{1,1}});
        add("Similar a película","film_like",{QJsonArray{0,0},QJsonArray{.06,.015},QJsonArray{.22,.18},QJsonArray{.52,.66},QJsonArray{.82,.92},QJsonArray{1,1}});
        add("Sombras levantadas","lift_shadows",{QJsonArray{0,0},QJsonArray{.14,.20},QJsonArray{.45,.50},QJsonArray{.78,.82},QJsonArray{1,1}});
        add("Alto contraste","high_contrast",{QJsonArray{0,0},QJsonArray{.18,.09},QJsonArray{.50,.50},QJsonArray{.82,.93},QJsonArray{1,1}});
        preset->addItem("Personalizada","custom");
        channel->setAccessibleName("Canal curva");
        preset->setAccessibleName("Preset curva");
        grid->addWidget(new QLabel("Canal curva"),19,0);
        grid->addWidget(channel,19,1,1,2);
        grid->addWidget(new QLabel("Preset curva"),20,0);
        grid->addWidget(preset,20,1,1,2);
        Sliders labels;
        black=labels.add(grid,21,"Negro curva",{},0,950,0,1000,3,false);
        white=labels.add(grid,23,"Blanco curva",{},50,1000,1000,1000,3,false);
        grid->addWidget(graph,25,0,1,3);
        grid->addWidget(resetCurve,26,0,1,3);
        grid->addWidget(resetTone,27,0,1,3);
        read({});
        QObject::connect(channel,&QComboBox::currentIndexChanged,graph,[this]{
            if(restoring)return;
            refresh();
            if(changed)changed();
        });
        QObject::connect(preset,&QComboBox::currentIndexChanged,graph,[this]{
            const auto key=preset->currentData().toString();
            if(shapes.contains(key))graph->curves[graph->active]=shapes[key];
            presets[graph->active]=key;
            graph->cancel();
            if(changed)changed();
        });
        graph->changing=[this]{if(changing)changing(false);};
        graph->edited=[this]{
            presets[graph->active]="custom";
            refresh();
            if(changed)changed();
        };
        for(auto *s:{black,white}){
            QObject::connect(s,&QSlider::valueChanged,graph,[this,s]{
                if(restoring)return;
                if(white->value()<black->value()+10){
                    QScopedValueRollback<bool> guard(restoring,true);
                    s->setValue(s==black?white->value()-10:black->value()+10);
                }
                refresh();
                if(s->isSliderDown()){
                    graph->rangeDragging=true;
                    if(changing)changing(true);
                }else if(changed)changed();
            });
            QObject::connect(s,&QSlider::sliderReleased,graph,[this]{
                graph->rangeDragging=false;
                graph->update();
                if(changed)changed();
            });
        }
        for(auto *button:{resetCurve,resetTone})
            QObject::connect(button,&QPushButton::clicked,graph,[this,button]{if(reset)reset(button==resetTone);});
    }
};
