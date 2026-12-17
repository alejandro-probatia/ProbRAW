    void paintMarkers(QPainter &painter,int y0,int width,int strip,int mask) const {
        if(!mask)return;
        painter.fillRect(0,y0,width,strip,QColor("#1f1f1f"));
        const int count=(mask&1)+((mask>>1)&1)+((mask>>2)&1)+((mask>>3)&1);
        const int largest=std::clamp(strip-4,6,18);
        const int gap=std::max(1,int(std::nearbyint(largest*.25)));
        const int side=std::min(largest,std::max(6,(width-4-gap*(count-1))/count));
        int left=std::max(2,(width-count*side-(count-1)*gap)/2);
        const int top=y0+std::max(1,(strip-side)/2);
        for(int flag:{1,2,4,8}){
            if(!(mask&flag))continue;
            const QRectF box(left,top,side,side);
            if(flag==1){
                painter.setPen(QPen(QColor("#d4d4d4"),1));
                painter.setBrush(QColor("#303030"));
                painter.drawRoundedRect(box.adjusted(.5,.5,-.5,-.5),2,2);
                auto font=painter.font();
                font.setBold(true);
                font.setPixelSize(std::max(6,int(side*.38)));
                painter.setFont(font);
                painter.setPen(QColor("#e6e6e6"));
                painter.drawText(box,Qt::AlignCenter,"ICC");
            }else if(flag==2){
                painter.setPen(Qt::NoPen);
                auto dot=[&](double x,double y,const char *color){
                    painter.setBrush(QColor(color));
                    painter.drawEllipse(QPointF(left+x*side,top+y*side),side*.31,side*.31);
                };
                dot(.42,.42,"#ef4444"); dot(.58,.42,"#22c55e"); dot(.50,.60,"#3b82f6");
            }else if(flag==4){
                auto circle=box.adjusted(1,1,-1,-1);
                painter.setPen(QPen(QColor("#d4d4d4"),1));
                painter.setBrush(QColor("#ffffff"));
                painter.drawPie(circle,90*16,180*16);
                painter.setBrush(QColor("#050505"));
                painter.drawPie(circle,-90*16,180*16);
                painter.setBrush(Qt::NoBrush);
                painter.drawEllipse(circle);
            }else{
                painter.setPen(Qt::NoPen);
                const double space=std::max(1.,side*.08),cell=(side-space)/2.;
                const char *colors[]={"#22c55e","#4a4a4a","#ef4444","#22c55e"};
                for(int n=0;n<4;++n){
                    painter.setBrush(QColor(colors[n]));
                    painter.drawRect(QRectF(left+(n%2)*(cell+space),top+(n/2)*(cell+space),cell,cell));
                }
            }
            left+=side+gap;
        }
    }

    void refreshMarkers(const QString &only={}){
        for(int row=0;row<files->count();++row){
            auto *item=files->item(row);
            const auto path=item->data(Qt::UserRole).toString();
            if(!only.isEmpty() && path!=only)continue;
            if(lazyStrip && !stripTiles.contains(path))continue;
            if(QDir::match(rawFilters,QFileInfo(path).fileName())){
                const int flags=thumbnail_badges(bytes(path));
                if(flags!=item->data(Qt::UserRole+2).toInt()){
                    item->setData(Qt::UserRole+2,flags);
                    setThumbnail(item);
                }
            }
        }
    }
