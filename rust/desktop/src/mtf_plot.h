// Qt adapter for the slanted-edge panel and its enlarged view. All numerical
// measurements are supplied by probraw_mtf, including the native pixel strip.
#pragma once
#include <QtWidgets/QtWidgets>
#include <algorithm>
#include <cmath>
#include <optional>

namespace probraw::ui {
class EdgePlot final:public QWidget{
    using Points=QList<double>;
    QString label;
    bool esf,mtf,ca;
    QJsonObject data,metrics;
    std::optional<QPointF> hover;
    Points x,y,r,g,b,rg,bg;
    QRect plot;
    double left=0,right=1,low=0,high=1;

    double px(double value)const{return plot.left()+(value-left)/(right-left)*plot.width();}
    double py(double value)const{return plot.bottom()-(value-low)/(high-low)*plot.height();}
    static QString fixed(double v,int places=3){return QString::number(v,'f',places);}
    static QString axis(double v){
        if(v==0. && std::signbit(v))return "-0";
        QString s=fixed(v,std::abs(v)>=100.?0:std::abs(v)>=10.?1:3);
        if(s.contains('.')){
            while(s.endsWith('0'))s.chop(1);
            if(s.endsWith('.'))s.chop(1);
        }
        return s;
    }
    static Points points(QJsonValue raw){
        Points v;
        for(auto item:raw.toArray())v.append(item.toDouble());
        return v;
    }
    Points ticks(double a,double z)const{
        Points out;
        if(mtf){
            for(double f=0;f<std::min(1.,std::max(.5,z))+.0625;f+=.125)out.append(f);
        }else{
            double span=z-a;
            if(span<=0.)return {a,z};
            double power=std::pow(10.,std::floor(std::log10(std::max(1.,span/8.))));
            double step=power;
            for(double factor:{1.,2.,5.,10.}){
                step=factor*power;
                if(span/step<=9.)break;
            }
            double start=std::ceil(a/step)*step,stop=std::floor(z/step)*step;
            for(int i=0;i<16 && start+i*step<stop+step*.5;i++)out.append(i?start+i*step:start);
        }
        if(out.isEmpty())return {a,z};
        return out;
    }
    std::optional<double> crossing(const Points &v,double level,bool normalize=false)const{
        if(v.size()!=x.size()||x.size()<2)return {};
        double base=normalize?v.first():0.;
        double span=normalize?*std::max_element(v.cbegin(),v.cend())-base:1.;
        if(span<=1e-6)return {};
        double a=(v.first()-base)/span;
        for(int i=1;i<v.size();++i){
            double z=std::max(a,(v[i]-base)/span);
            if(a<=level&&level<=z){
                if(std::abs(z-a)<=1e-12)return x[i];
                return x[i-1]+(level-a)/(z-a)*(x[i]-x[i-1]);
            }
            a=z;
        }
        return {};
    }
    void range(){
        const auto bounds=std::minmax_element(x.cbegin(),x.cend());
        left=*bounds.first;right=*bounds.second;
        const auto limits=std::minmax_element(y.cbegin(),y.cend());
        low=*limits.first;high=*limits.second;
        if(mtf){
            left=std::min(left,0.);
            right=right>.5?1.:.5;
            high=std::max(1.,high*1.05);low=0.;
            return;
        }
        if(ca||esf){
            const auto center=crossing(ca?g:y,.5).value_or(.5*(left+right));
            const auto half=ca?std::min(30.,std::max({6.,metrics["ca_edge_width"].toDouble()*3.,metrics["ca_crossing"].toDouble()*8.})):10.;
            left=std::max(left,center-half);right=std::min(right,center+half);
        }
        if(ca){
            double span=std::max(std::abs(low),std::abs(high));
            for(auto &v:{rg,bg})for(double z:v)span=std::max(span,std::abs(z));
            high=std::clamp(span*1.35,.02,.35);low=-high;
        }else{
            double pad=high>low?(high-low)*.08:.5;
            low-=pad;high+=pad;
        }
    }
    void axes(QPainter &p){
        auto font=p.font();
        font.setPointSize(std::max(7,font.pointSize()-1));p.setFont(font);
        const auto major=ticks(left,right);
        if(mtf || (major.size()>1&&major[1]-major[0]>1.)){
            const double step=mtf?(right<=.55?.025:.0625):std::max(1.,(major[1]-major[0])/5.);
            const double start=mtf?0.:std::floor(left/step)*step;
            p.setPen(QPen(QColor("#333333"),1));
            for(int i=0;i<100 && start+i*step<right+.5*step;i++){
                double v=start+i*step;
                if(v<left||v>right||std::any_of(major.cbegin(),major.cend(),[v](double a){return std::round(a*1e6)==std::round(v*1e6);}))continue;
                p.drawLine(int(px(v)),plot.top(),int(px(v)),plot.bottom());
            }
        }
        for(double v:major){
            p.setPen(QPen(QColor("#454545"),1));
            p.drawLine(int(px(v)),plot.top(),int(px(v)),plot.bottom());
            p.setPen(QPen(QColor("#a8a8a8"),1));
            p.drawText(QRectF(px(v)-28,plot.bottom()+3,56,16),Qt::AlignHCenter|Qt::AlignTop,axis(v));
        }
        for(double v:ticks(low,high)){
            p.setPen(QPen(QColor("#454545"),1));
            p.drawLine(plot.left(),int(py(v)),plot.right(),int(py(v)));
            p.setPen(QPen(QColor("#a8a8a8"),1));
            p.drawText(QRectF(plot.left()-50,py(v)-8,44,16),Qt::AlignRight|Qt::AlignVCenter,axis(v));
        }
        p.setPen(QPen(QColor("#5c5c5c"),1));p.drawRect(plot);
        if(esf)for(double v:major){
            p.setPen(QPen(QColor("#7a7a7a"),1));
            p.drawLine(int(px(v)),plot.top(),int(px(v)),plot.top()+6);
            p.setPen(QPen(QColor("#d8d8d8"),1));
            p.drawText(QRectF(px(v)-24,plot.top()+6,48,14),Qt::AlignHCenter|Qt::AlignTop,axis(v));
        }
    }
    void curve(QPainter &p,const Points &v,const QPen &pen,int band=0){
        QPainterPath path;
        for(int i=0;i<x.size()&&i<v.size();++i){
            if(x[i]<left||x[i]>right||(band<0&&x[i]>.5)||(band>0&&x[i]<.5))continue;
            if(path.elementCount())path.lineTo(px(x[i]),py(v[i]));else path.moveTo(px(x[i]),py(v[i]));
        }
        if(path.elementCount()){p.setPen(pen);p.drawPath(path);}
    }
    void strip(QPainter &p){
        auto samples=data["pixels"].toArray();
        if(samples.isEmpty()&&esf&&right-left<1000.){
            int i=0;
            for(double z=std::floor(left);z<=std::ceil(right);z++){
                while(i+1<x.size()&&x[i+1]<=z)++i;
                auto gray=y[i];
                if(i+1<x.size()&&z>x[i])gray+=(y[i+1]-y[i])/(x[i+1]-x[i])*(z-x[i]);
                samples.append(QJsonArray{z,gray,gray,gray});
            }
        }
        if(samples.isEmpty())return;
        QRectF bar(plot.left(),plot.top()+(esf?21:4),plot.width(),esf?16:18);
        p.setPen(QPen(QColor("#5a5a5a"),1));p.drawRect(bar);
        for(auto raw:samples){
            auto item=raw.toArray();
            if(item.size()!=4)continue;
            double v=item[0].toDouble();
            if(v+.5<left||v-.5>right)continue;
            auto byte=[](double a){return int(std::nearbyint(std::clamp(a,0.,1.)*255.));};
            int gray=byte(.2126*item[1].toDouble()+.7152*item[2].toDouble()+.0722*item[3].toDouble());
            QColor color=esf?QColor(gray,gray,gray):QColor(byte(item[1].toDouble()),byte(item[2].toDouble()),byte(item[3].toDouble()));
            double x0=px(std::max(left,v-.5)),x1=px(std::min(right,v+.5));
            p.fillRect(QRectF(x0,bar.top()+1,x1>x0?x1-x0:1.,bar.height()-2),color);
        }
        p.setPen(QPen(QColor("#d8d8d8"),1));
        p.drawText(bar.adjusted(6,0,-6,0),Qt::AlignVCenter|Qt::AlignLeft,esf?"tonos de pixeles del borde":"fila de pixeles del borde");
    }
    void box(QPainter &p,const QRectF &anchor,const QStringList &lines,bool alignRight){
        if(lines.isEmpty())return;
        auto fm=p.fontMetrics();int width=0;
        for(auto &text:lines)width=std::max(width,fm.horizontalAdvance(text)+14);
        QRectF panel(alignRight?anchor.right()-width:anchor.left(),anchor.top(),width,fm.height()*lines.size()+8);
        p.setPen(QPen(QColor("#454545"),1));
        p.setBrush(QColor(15,23,42,210));p.drawRoundedRect(panel,4,4);
        p.setPen(QPen(QColor("#e6e6e6"),1));
        for(int i=0;i<lines.size();i++)
            p.drawText(QRectF(panel.left()+7,panel.top()+4+fm.height()*i,width-14,fm.height()),
                       Qt::AlignVCenter|(alignRight?Qt::AlignRight:Qt::AlignLeft),lines[i]);
    }
    void marker(QPainter &p,double f,double v,QColor color){
        if(f<left||f>right)return;
        p.setPen(QPen(color,1,Qt::DashLine));
        p.drawLine(int(px(f)),int(py(v)),int(px(f)),plot.bottom());
        p.drawLine(plot.left(),int(py(v)),int(px(f)),int(py(v)));
        p.setBrush(color);p.setPen(QPen(color,1));
        p.drawEllipse(QPointF(px(f),py(v)),4.,4.);
    }
    void modulation(QPainter &p){
        const double nyquist=px(.5);
        if(right>.5)p.fillRect(QRectF(nyquist,plot.top(),plot.right()-nyquist,plot.height()),QColor(239,68,68,18));
        p.setPen(QPen(QColor("#ef4444"),1,Qt::DashDotLine));
        p.drawLine(int(nyquist),plot.top(),int(nyquist),plot.bottom());
        curve(p,y,QPen(QColor("#38bdf8"),2),-1);
        curve(p,y,QPen(QColor("#f97316"),2,Qt::DashLine),1);
        auto fm=p.fontMetrics();
        for(int percent:{50,30,10}){
            double v=py(percent/100.);
            if(v<plot.top()||v>plot.bottom())continue;
            p.setPen(QPen(QColor("#f59e0b"),1,Qt::DashLine));
            p.drawLine(plot.left(),int(v),plot.right(),int(v));
            auto text="MTF"+QString::number(percent);
            QRectF badge(plot.left()+5,v-fm.height()-2,fm.horizontalAdvance(text)+10,fm.height()+4);
            p.setPen(QPen(QColor("#92400e"),1));p.setBrush(QColor(15,23,42,190));
            p.drawRoundedRect(badge,3,3);
            p.setPen(QPen(QColor("#fde68a"),1));p.drawText(badge,Qt::AlignCenter,text);
        }
    }
    void differences(QPainter &p){
        p.setPen(QPen(QColor("#7a7a7a"),1,Qt::DashLine));
        p.drawLine(plot.left(),int(py(0)),plot.right(),int(py(0)));
        curve(p,rg,QPen(QColor("#ef4444"),2));
        curve(p,bg,QPen(QColor("#3b82f6"),2));
        curve(p,y,QPen(QColor("#d946ef"),2,Qt::DotLine));
        auto fm=p.fontMetrics();
        double h=fm.height()+12;
        QRectF panel(plot.right()-154,plot.bottom()-h-8,146,h);
        p.setPen(QPen(QColor("#454545"),1));p.setBrush(QColor(15,23,42,210));p.drawRoundedRect(panel,4,4);
        int start=int(panel.left())+8,mid=int(panel.center().y());
        auto key=[&](QString text,QColor color){
            p.setPen(QPen(color,3));p.drawLine(start,mid,start+12,mid);
            p.setPen(QPen(QColor("#e6e6e6"),1));
            p.drawText(QRectF(start+16,panel.top()+4,34,fm.height()),Qt::AlignVCenter,text);
            start+=44;
        };
        key("R-G",QColor("#ef4444"));key("B-G",QColor("#3b82f6"));key("CA",QColor("#d946ef"));
    }
    void rise(QPainter &p){
        auto a=crossing(y,.1,true),z=crossing(y,.9,true);
        if(!a||!z||((*a<left||*a>right)&&(*z<left||*z>right)))return;
        double u=px(*a),v=px(*z);
        p.setPen(QPen(QColor("#e879f9"),1,Qt::DashLine));
        for(double f:{u,v})p.drawLine(int(f),plot.top(),int(f),plot.bottom());
        p.setPen(QPen(QColor("#f7f7f7"),1));
        double j=std::min(std::max(plot.top()+34.,(py(.1)+py(.9))*.5),plot.bottom()-24.);
        p.drawLine(int(u),int(j),int(v),int(j));
        for(double f:{u,v})p.drawLine(int(f),int(j-4),int(f),int(j+4));
        QString text="10-90 rise: "+fixed(std::abs(*z-*a),2)+" px";
        auto fm=p.fontMetrics();int w=fm.horizontalAdvance(text);
        auto start=std::min(std::max(plot.left()+8.,(u+v)*.5-w*.5-8.),plot.right()-w-20.);
        box(p,QRectF(start,j-fm.height()-8,w+16,fm.height()+6),{text},false);
    }
    void annotations(QPainter &p){
        QStringList notes;
        const auto roi=data["roi"].toArray();
        if(roi.size()==4){
            double w=roi[2].toInt(),h=roi[3].toInt();
            notes<<QString("ROI: %1 x %2 px (%3 Mpix)").arg(w).arg(h).arg(fixed(w*h/1000000.));
        }
        notes<<"Muestras: "+QString::number(y.size());
        box(p,plot.adjusted(8,esf||ca?42:8,-8,-8),notes,false);
        notes.clear();
        if(esf)rise(p);
        if(mtf){
            auto mark=[&](QString key,double v,QColor color){
                if(!metrics[key].isDouble())return;
                double f=metrics[key].toDouble();
                notes<<key.toUpper()+": "+fixed(f)+" c/p";
                marker(p,f,v,color);
            };
            mark("mtf50",.5,QColor("#f7f7f7"));mark("mtf50p",.5,QColor("#a78bfa"));
            mark("mtf30",.3,QColor("#fb923c"));mark("mtf10",.1,QColor("#facc15"));
            box(p,plot.adjusted(8,8,-8,-8),notes,true);
        }
        if(ca){
            auto signedPx=[](double v){return (std::signbit(v)?QString():QString("+"))+fixed(v)+" px";};
            if(metrics["ca_area"].isDouble())notes<<"CA area: "+fixed(metrics["ca_area"].toDouble())+" px";
            if(metrics["ca_crossing"].isDouble())notes<<"CA cruce: "+fixed(metrics["ca_crossing"].toDouble())+" px";
            if(metrics["ca_red_green"].isDouble()&&metrics["ca_blue_green"].isDouble())
                notes<<"R-G: "+signedPx(metrics["ca_red_green"].toDouble())+"  B-G: "+signedPx(metrics["ca_blue_green"].toDouble());
            if(metrics["ca_edge_width"].isDouble())notes<<"10-90: "+fixed(metrics["ca_edge_width"].toDouble(),2)+" px";
            box(p,plot.adjusted(8,34,-8,-8),notes,true);
            if(auto f=crossing(r,.5))marker(p,*f,0.,QColor("#ef4444"));
            if(auto f=crossing(g,.5))marker(p,*f,0.,QColor("#22c55e"));
            if(auto f=crossing(b,.5))marker(p,*f,0.,QColor("#3b82f6"));
        }
    }
    void coordinates(QPainter &p){
        if(!hover||!plot.contains(hover->toPoint()))return;
        double u=std::clamp(left+(hover->x()-plot.left())/plot.width()*(right-left),left,right);
        double v=std::clamp(high-(hover->y()-plot.top())/plot.height()*(high-low),low,high);
        p.setPen(QPen(QColor("#e6e6e6"),1,Qt::DotLine));
        p.drawLine(int(px(u)),plot.top(),int(px(u)),plot.bottom());
        p.drawLine(plot.left(),int(py(v)),plot.right(),int(py(v)));
        auto text="x="+axis(u)+"  y="+axis(v)+(mtf&&u>.5?" post-Nyquist":"");
        auto fm=p.fontMetrics();
        double w=fm.horizontalAdvance(text)+14,h=fm.height()+8;
        QRectF hint(std::min(std::max(plot.left()+4.,px(u)+8.),plot.right()-w-4.),
                    std::max(plot.top()+4.,py(v)-h-8.),w,h);
        p.setPen(QPen(QColor("#454545"),1));p.setBrush(QColor(15,23,42,230));
        p.drawRoundedRect(hint,4,4);
        p.setPen(QPen(QColor("#f7f7f7"),1));
        p.drawText(hint.adjusted(7,0,-7,0),Qt::AlignVCenter|Qt::AlignLeft,text);
    }
public:
    explicit EdgePlot(const QString &name):label(name),esf(name=="ESF"),mtf(name=="MTF"),ca(name=="CA lateral"){
        setMouseTracking(true);
        setMinimumHeight(260);
        setSizePolicy(QSizePolicy::Expanding,QSizePolicy::Fixed);
    }
    void mouseMoveEvent(QMouseEvent *e)override{hover=e->position();update();QWidget::mouseMoveEvent(e);}
    void leaveEvent(QEvent *e)override{hover.reset();update();QWidget::leaveEvent(e);}
    void setSeries(const QJsonObject &samples){
        data=samples;
        metrics=samples["metrics"].toObject();
        x=points(samples[mtf?"frequency_extended":"distance"]);
        y=points(samples[mtf?"mtf_extended":ca?QString("difference"):label.toLower()]);
        if(mtf&&x.isEmpty()){x=points(samples["frequency"]);y=points(samples["mtf"]);}
        if(ca){
            r=points(samples["red"]);g=points(samples["green"]);b=points(samples["blue"]);
            rg.clear();bg.clear();
            for(int i=0;i<std::min({r.size(),g.size(),b.size()});i++){
                rg.append(r[i]-g[i]);bg.append(b[i]-g[i]);
            }
        }
        update();
    }
    void paintEvent(QPaintEvent *)override{
        QPainter p(this);p.setRenderHint(QPainter::Antialiasing);
        p.fillRect(rect(),QColor("#202020"));plot=rect().adjusted(56,22,-18,-44);
        p.fillRect(plot,QColor("#181818"));
        p.setPen(QPen(QColor("#d8d8d8"),1));
        QString title=ca?(data.isEmpty()?"CA lateral RGB":"CA lateral: diferencias RGB"):label;
        p.drawText(rect().adjusted(8,2,-8,-4),Qt::AlignTop|Qt::AlignLeft,title);
        if(!data.isEmpty()){
            p.drawText(rect().adjusted(8,0,-8,-8),Qt::AlignBottom|Qt::AlignHCenter,
                mtf?"ciclos/píxel":ca?"pixeles":"distancia al borde (px)");
            p.save();p.translate(14,rect().center().y());p.rotate(-90);
            p.drawText(QRectF(-72,-8,144,16),Qt::AlignCenter,mtf?"modulación":esf?"señal normalizada":ca?"diferencia normalizada":"derivada");
            p.restore();
        }
        if(x.size()<2||y.size()!=x.size()){
            p.setPen(QPen(QColor("#454545"),1));
            for(int i=0;i<5;i++){
                int u=plot.left()+plot.width()*i/4,v=plot.top()+plot.height()*i/4;
                p.drawLine(u,plot.top(),u,plot.bottom());p.drawLine(plot.left(),v,plot.right(),v);
            }
            p.setPen(QPen(QColor("#a8a8a8"),1));
            p.drawText(plot,Qt::AlignCenter,"Selecciona una ROI de borde inclinado");
            return;
        }
        range();
        if(!(right>left&&high>low))return;
        axes(p);
        if(esf||ca)strip(p);
        if(mtf)modulation(p);
        else if(ca)differences(p);
        else curve(p,y,QPen(QColor("#38bdf8"),2));
        annotations(p);
        coordinates(p);
    }
};
}
