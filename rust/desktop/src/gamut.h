// Orthographic Lab D50 projection. Profile B is solid, A is wireframe.
// In 2D intersect each triangle with the requested L* plane.
class GamutPlot final:public QWidget{
    using P=std::array<double,3>;
    using Face=std::array<int,4>;
    std::vector<P> wire,solid;
    std::vector<Face> faces;
    QPointF last;
    double yaw=-0.56,tilt=0.32;
    QPointF project(P v)const{
        if(slice)return {v[1],-v[2]};
        const double x=v[1]*cos(yaw)-v[2]*sin(yaw),y=v[1]*sin(yaw)+v[2]*cos(yaw);
        return {x,y*sin(tilt)-(v[0]-50)*cos(tilt)*1.55};
    }
    double depth(P v)const{
        return (v[1]*sin(yaw)+v[2]*cos(yaw))*cos(tilt)+(v[0]-50)*sin(tilt)*1.55;
    }
    void section(QPainter &p,const std::vector<P> &mesh,QColor color){
        p.setPen(QPen(color,2,Qt::SolidLine,Qt::RoundCap));
        p.setBrush(Qt::NoBrush);
        for(auto face:faces)for(auto tri:{std::array<int,3>{0,1,2},std::array<int,3>{0,2,3}}){
            QPolygonF cuts;
            for(int j=0;j<3;j++){
                auto x=mesh.at(face[tri[j]]),y=mesh.at(face[tri[(j+1)%3]]);
                if((x[0]<lightness)==(y[0]<lightness))continue;
                double t=(lightness-x[0])/(y[0]-x[0]);
                cuts << project(x)*(1-t)+project(y)*t;
            }
            if(cuts.size()==2)p.drawLine(cuts[0],cuts[1]);
        }
    }
public:
    bool slice=false;
    double lightness=50.;
    GamutPlot(){setMinimumSize(420,320);setObjectName("gamutPlot");}
    void load(const QJsonObject &payload){
        auto read=[](QJsonArray rows){
            std::vector<P> points;
            for(const auto row:rows){auto v=row.toArray();points.push_back({v[0].toDouble(),v[1].toDouble(),v[2].toDouble()});}
            return points;
        };
        wire=read(payload["wire"].toArray());solid=read(payload["solid"].toArray());
        faces.clear();
        for(auto item:payload["quads"].toArray()){
            const auto f=item.toArray();
            faces.push_back({f[0].toInt(),f[1].toInt(),f[2].toInt(),f[3].toInt()});
        }
        update();
    }
    void mousePressEvent(QMouseEvent *e)override{last=e->position();}
    void mouseMoveEvent(QMouseEvent *e)override{
        if(!slice && (e->buttons()&Qt::LeftButton)){
            auto diff=e->position()-last;last=e->position();
            yaw+=diff.x()*.008; tilt=std::clamp(tilt+diff.y()*.008,-1.5,1.5);update();
        }
    }
    void paintEvent(QPaintEvent*)override{
        QPainter p(this);p.fillRect(rect(),QColor("#171a1e"));p.setRenderHint(QPainter::Antialiasing);
        p.translate(width()/2.,height()/2.);
        double scale=std::min(width(),height())/310.;p.scale(scale,scale);
        p.setPen(QPen(QColor("#424851"),0));
        for(int i=-120;i<=120;i+=20){
            double v=i;
            p.drawLine(project({50.,-120.,v}),project({50.,120.,v}));
            p.drawLine(project({50.,v,-120.}),project({50.,v,120.}));
        }
        QFont font=p.font();font.setPixelSize(11);p.setFont(font);
        auto axis=[&](P start,P end,QString label){
            p.setPen(QPen(QColor("#a6abb0"),0));p.drawLine(project(start),project(end));
            p.drawText(project(end)+QPointF(3,4),label);
        };
        axis({50.,-128.,0.},{50.,128.,0.},"a*");axis({50.,0.,-128.},{50.,0.,128.},"b*");
        if(slice){section(p,solid,QColor("#ff994d"));section(p,wire,QColor("#62d8ff"));return;}
        axis({0.,0.,0.},{112.,0.,0.},"L*");
        std::vector<std::pair<double,int>> order;
        for(int i=0;i<int(faces.size());i++){
            double d=0;for(int id:faces[i])d+=depth(solid[id]);order.emplace_back(d,i);
        }
        std::sort(order.begin(),order.end());
        for(auto [z,i]:order){
            QPolygonF poly;
            double l=0;for(int id:faces[i]){poly<<project(solid[id]);l+=solid[id][0];}
            auto tint=QColor::fromHslF(.072,.63,std::clamp(.19+l*.0012+z*.00012,.18,.78),.94);
            p.setPen(QPen(tint,.55));p.setBrush(tint);p.drawPolygon(poly);
        }
        p.setBrush(Qt::NoBrush);p.setPen(QPen(QColor(104,221,255,148),.52));
        for(auto f:faces){QPolygonF poly;for(int id:f)poly<<project(wire[id]);p.drawPolygon(poly);}
    }
};
