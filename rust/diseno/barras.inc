// Exercise tab overflow using the same mouse events as the native application.
{
    states["scale"]=windowHandle()->devicePixelRatio();
    QJsonArray navigation;
    const auto click=[&](QWidget *target,const QPoint &p){
        const auto win=target->mapTo(this,p),screen=target->mapToGlobal(p);
        require(childAt(win)==target,"El destino está cubierto");
        for(bool press:{true,false}){
            QMouseEvent e(press?QEvent::MouseButtonPress:QEvent::MouseButtonRelease,
                p,win,screen,Qt::LeftButton,press?Qt::LeftButton:Qt::NoButton,Qt::NoModifier);
            QApplication::sendEvent(target,&e);
        }
        QApplication::processEvents();
    };
    const auto test=[&](QTabWidget *pages,const QString &name,int width){
        const bool work=pages==right;
        left->setCurrentIndex(work?0:1);
        const int l=work?280:width,r=work?width:370;
        split->setSizes({l,split->width()-l-r,r});
        pages->setCurrentIndex(0);
        settle();
        auto *bar=pages->tabBar();
        require(bar->isVisible() && bar->count()==4,"Faltan pestañas");
        QJsonObject result{{"key",name},{"requested",width},{"width",bar->width()}};
        QJsonArray titles,arrows,active;
        for(int i=0;i<4;i++) titles.append(bar->tabText(i));
        for(const auto direction:{Qt::RightArrow,Qt::LeftArrow}){
            QToolButton *button=nullptr;
            for(auto *b:bar->findChildren<QToolButton*>())
                if(b->arrowType()==direction && b->isVisible())button=b;
            if(!button)continue;
            const auto key=name+"-"+QString::number(width)+(direction==Qt::RightArrow?"-right":"-left");
            auto geometry=button->geometry();
            QJsonObject point{{"button",key},{"enabled",button->isEnabled()},
                {"x",geometry.x()},{"y",geometry.y()},{"w",geometry.width()},{"h",geometry.height()}};
            require(bar->grab().save(dir.filePath(key+".png")),"Falta la barra de pestañas");
            QJsonArray steps;
            steps.append(bar->tabRect(0).x());
            for(int i=0;i<6 && button->isEnabled();i++){
                click(button,button->rect().center());
                steps.append(bar->tabRect(0).x());
            }
            point["steps"]=steps;
            point["stopped"]=!button->isEnabled();
            arrows.append(point);
        }
        auto select=[&](int i){
            QRect hit=bar->rect().intersected(bar->tabRect(i));
            for(auto *b:bar->findChildren<QToolButton*>())
                if(b->isVisible())hit.setRight(qMin(hit.right(),b->x()-1));
            if(hit.width()<5){
                auto direction=bar->tabRect(i).left()<=0?Qt::LeftArrow:Qt::RightArrow;
                for(auto *b:bar->findChildren<QToolButton*>())
                    if(b->isVisible() && b->isEnabled() && b->arrowType()==direction)
                        click(b,b->rect().center());
                hit=bar->rect().intersected(bar->tabRect(i));
                for(auto *b:bar->findChildren<QToolButton*>())
                    if(b->isVisible())hit.setRight(qMin(hit.right(),b->x()-1));
            }
            if(hit.isValid())click(bar,hit.center());
            active.append(pages->currentIndex());
        };
        for(int i:{1,2,3,2,1,0})select(i);
        result["arrows"]=arrows;
        result["titles"]=titles;
        result["active"]=active;
        navigation.append(result);
    };
    for(int width:{280,370,450,620})test(right,"ajustes",width);
    for(int width:{215,280,330,450})test(analysisTabs,"diagnostico",width);
    states["navigation"]=navigation;
}
