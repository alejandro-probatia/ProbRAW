// Monitor-space overlays. Positions and radii in the model remain image pixels.
static void drawSamples(QPainter &p,const QTransform &map,const QJsonArray &samples,int selected){
    p.save();
    p.setRenderHint(QPainter::Antialiasing);
    // ImagePanel has a pixel-sized base font. Its numbered overlay uses
    // an eight-point bold face, independent of the window's point size.
    auto font=p.font();font.setBold(true);font.setPointSize(8);p.setFont(font);
    for(int i=0;i<samples.size();++i){
        auto s=samples.at(i).toObject();
        auto center=map.map(QPointF(s["x"].toDouble(),s["y"].toDouble()));
        int r=i==selected?12:10;
        QRectF target(center.x()-r,center.y()-r,2*r,2*r);
        QColor fill(s["marker_color"].toString()),ink(s["marker_text_color"].toString());
        if(!fill.isValid())fill=QColor("#22d3ee");
        if(!ink.isValid())ink=Qt::white;
        fill.setAlpha(220);
        QColor outline(i==selected?"#fbbf24":ink.lightnessF()<0.5?"#ffffff":"#202020");
        p.setPen(QPen(outline,i==selected?4:3));
        p.setBrush(fill);p.drawEllipse(target);p.setPen(ink);p.drawText(target,Qt::AlignCenter,QString::number(i+1));
        p.setPen(QPen(outline,i==selected?2:1));
        for(auto dir:{QPointF(1,0),QPointF(0,1),QPointF(-1,0),QPointF(0,-1)})
            p.drawLine(center+dir*(i==selected?7:6),center+dir*(i==selected?18:15));
    }
    p.restore();
}

static QPoint samplePixel(QPointF pos,QSize size){
    return {std::clamp(int(std::nearbyint(pos.x())),0,size.width()-1),
            std::clamp(int(std::nearbyint(pos.y())),0,size.height()-1)};
}

static QRect sampleBounds(QPoint point,int r,QSize size){
    return QRect(point-QPoint(r,r),point+QPoint(r,r)).intersected(QRect(QPoint(),size));
}

static void magnify(QPainter &p,QRect bounds,const QImage &screen,QPointF pos,QPoint anchor,int radius){
    auto center=samplePixel(pos,screen.size());
    auto patch=sampleBounds(center,std::max(6,radius+4),screen.size());
    int pitch=std::clamp(176/std::max(patch.width(),patch.height()),5,14);
    QRect lens(anchor+QPoint(18,18),patch.size()*pitch+QSize(16,40));
    if(lens.right()>bounds.right()-6)lens.moveRight(anchor.x()-18);
    if(lens.bottom()>bounds.bottom()-6)lens.moveBottom(anchor.y()-18);
    if(lens.left()<6)lens.moveLeft(6);
    if(lens.top()<6)lens.moveTop(6);
    p.save();p.setRenderHint(QPainter::Antialiasing);
    p.setPen(QColor("#7a7a7a"));p.setBrush(QColor(15,23,42,235));p.drawRoundedRect(lens,6,6);
    auto grid=lens.adjusted(8,8,-8,-32);
    p.setRenderHint(QPainter::Antialiasing,false);p.setRenderHint(QPainter::SmoothPixmapTransform,false);
    p.drawImage(grid,screen,patch);
    p.setPen(QPen(QColor(255,255,255,55),1));
    for(int x=grid.left();x<=grid.right()+1;x+=pitch)p.drawLine(x,grid.top(),x,grid.bottom());
    for(int y=grid.top();y<=grid.bottom()+1;y+=pitch)p.drawLine(grid.left(),y,grid.right(),y);
    auto r=sampleBounds(center,radius,screen.size());
    p.setPen(QPen(QColor("#fbbf24"),2));p.setBrush(Qt::NoBrush);
    p.drawRect(QRect(grid.topLeft()+(r.topLeft()-patch.topLeft())*pitch,r.size()*pitch));
    p.setPen(Qt::white);
    p.drawText(lens.adjusted(8,0,-8,-6),Qt::AlignBottom|Qt::AlignLeft,QString("%1x%1 | x=%2, y=%3").arg(radius*2+1).arg(center.x()).arg(center.y()));
    p.restore();
}

// Keep the original plain text for accessibility. A long, unbroken sample
// name may wrap within the word, without forcing every card to scroll sideways.
class SampleText final : public QLabel {
    int flags(int w) const {
        const int normal=Qt::AlignLeft|Qt::AlignTop|Qt::TextWordWrap;
        const auto bounds=fontMetrics().boundingRect(QRect(0,0,w,0),normal,text());
        return bounds.width()>w?normal|Qt::TextWrapAnywhere:normal;
    }
public:
    explicit SampleText(const QString &value):QLabel(value){
        setTextFormat(Qt::PlainText);
        setWordWrap(true);
        auto policy=sizePolicy();policy.setHorizontalPolicy(QSizePolicy::Ignored);
        setSizePolicy(policy);
    }
    int heightForWidth(int w) const override{
        return fontMetrics().boundingRect(QRect(0,0,std::max(1,w),0),flags(w),text()).height();
    }
    QSize minimumSizeHint() const override{return {0,fontMetrics().height()};}
    QSize sizeHint() const override{return minimumSizeHint();}
protected:
    void paintEvent(QPaintEvent *) override{
        QPainter p(this);
        p.setPen(palette().color(foregroundRole()));
        p.drawText(rect(),flags(width()),text());
    }
};

// Preserve Tab between cells, and let it leave each table at its boundary.
// Otherwise QTableWidget wraps to the first cell indefinitely.
class SampleTable final : public QTableWidget {
protected:
    bool focusNextPrevChild(bool next) override{
        if(currentIndex().isValid() && currentRow()==(next?rowCount()-1:0)
                && currentColumn()==(next?columnCount()-1:0))
            return QWidget::focusNextPrevChild(next);
        return QTableWidget::focusNextPrevChild(next);
    }
};

class SamplePlot final:public QWidget{
    static QPolygonF hull(QPolygonF points){
        std::sort(points.begin(),points.end(),[](auto a,auto b){return a.x()==b.x()?a.y()<b.y():a.x()<b.x();});
        points.erase(std::unique(points.begin(),points.end()),points.end());
        if(points.size()<3)return points;
        QPolygonF result;
        for(int pass=0;pass<2;++pass){
            auto start=result.size();
            for(auto p:points){
                while(result.size()>=start+2){
                    auto a=result.at(result.size()-2),u=result.last()-a,v=p-a;
                    if(u.x()*v.y()>u.y()*v.x())break;
                    result.removeLast();
                }
                result.append(p);
            }
            result.removeLast();
            std::reverse(points.begin(),points.end());
        }
        return result;
    }
    QJsonArray groups;
    bool pending=false;
    double limit=120.;
    QMap<QString,QPolygonF> points;
    QMap<QString,QString> labels;
public:
    SamplePlot(){setMinimumHeight(170);setMaximumHeight(240);}
    void setData(const QJsonObject &data){
        groups=data["groups"].toArray();
        points.clear();labels.clear();limit=0;pending=false;
        QMap<QString,QList<double>> light;
        for(const auto &item:data["samples"].toArray()){
            const auto s=item.toObject();
            if(s["reading_status"].toString().trimmed().compare("ok",Qt::CaseInsensitive)!=0){
                pending=true;
                continue;
            }
            auto lab=s["lab"].toArray();auto name=s["group"].toString();
            if(lab.size()!=3)continue;
            auto a=lab[1].toDouble(),b=lab[2].toDouble();
            limit=std::max({limit,std::abs(a),std::abs(b)});
            points[name].append(QPointF(a,b));light[name].append(lab[0].toDouble());
        }
        limit=points.isEmpty()?120.:std::clamp(std::ceil(limit/20.)*20.,80.,220.);
        QStringList legend{"Comparacion de conjuntos en Lab a*b*"};
        for(const auto &group:groups){
            const auto name=group.toString();
            if(!points.contains(name))continue;
            const auto &levels=light[name];
            auto mm=std::minmax_element(levels.cbegin(),levels.cend());
            const auto label=QString("%1 (%2) L* %3-%4").arg(name).arg(points[name].size()).arg(*mm.first,0,'f',0).arg(*mm.second,0,'f',0);
            labels[name]=label;
            legend.append(label);
        }
        if(pending)legend.append(tr("Lecturas pendientes de recálculo"));
        setToolTip(Qt::convertFromPlainText(legend.join('\n')));
        update();
    }
    void paintEvent(QPaintEvent *)override{
        const char *palette[]={"#38bdf8","#f97316","#22c55e","#e879f9","#facc15","#fb7185","#a78bfa","#2dd4bf"};
        QPainter p(this);p.setRenderHint(QPainter::Antialiasing);p.fillRect(rect(),QColor("#202020"));
        const bool narrow=width()<284;
        auto plot=rect().adjusted(8,8,narrow?-8:-116,narrow?-50:-24);
        if(plot.width()<=50||plot.height()<=50)return;
        if(pending && points.isEmpty()){
            p.setPen(QColor("#d8d8d8"));
            p.drawText(rect().adjusted(6,6,-6,-6),Qt::AlignCenter|Qt::TextWordWrap,
                       tr("Lecturas pendientes de recálculo"));
            return;
        }
        double scale=std::min(plot.width(),plot.height())*.46/limit;
        auto center=QPointF(plot.center());
        auto map=[&](QPointF pt){return center+QPointF(pt.x(),-pt.y())*scale;};
        p.setPen(QColor("#3a3a3a"));
        for(int i=40;i<=limit;i+=40)p.drawEllipse(center,scale*i,scale*i);
        p.setPen(QColor("#5c5c5c"));
        p.drawLine(map({-limit,0}),map({limit,0}));p.drawLine(map({0,-limit}),map({0,limit}));
        p.setPen(QColor("#d8d8d8"));
        p.drawText(map({limit,0})+QPointF(-18,-6),"a*");p.drawText(map({0,limit})+QPointF(4,12),"b*");
        if(points.isEmpty()){
            p.setPen(QColor("#a6a6a6"));
            p.drawText(plot,Qt::AlignCenter|Qt::TextWordWrap,"Sin conjuntos de muestras");return;
        }
        int x=narrow?8:plot.right()+12,y=narrow?plot.bottom()+4:plot.top()+2;
        const int line=fontMetrics().height()+3;
        for(int i=0;i<groups.size();++i){
            auto name=groups[i].toString();if(!points.contains(name))continue;
            QColor color(palette[i%8]);
            auto pts=points[name],outline=hull(pts);
            if(outline.size()>=3){
                for(auto &pt:outline)pt=map(pt);
                color.setAlpha(44);p.setBrush(color);color.setAlpha(230);p.setPen(QPen(color,1.6));p.drawPolygon(outline);
            }
            color.setAlpha(215);p.setPen(Qt::NoPen);p.setBrush(color);
            for(auto pt:pts)p.drawEllipse(map(pt),3.2,3.2);
            const auto &label=labels[name];
            if(y+line>height()-(narrow?0:22))continue;
            color.setAlpha(255);p.setBrush(color);p.drawRect(QRectF(x,y+4,9,9));p.setPen(QColor("#d8d8d8"));
            const int available=width()-x-16;
            p.drawText(QRectF(x+14,y,available,line),Qt::AlignLeft,fontMetrics().elidedText(label,Qt::ElideRight,available));
            y+=line;
        }
        if(!narrow){
            p.setPen(QColor("#a6a6a6"));
            p.drawText(rect().adjusted(8,0,-8,-4),Qt::AlignLeft|Qt::AlignBottom,"Comparacion de conjuntos en Lab a*b*");
        }
    }
};
