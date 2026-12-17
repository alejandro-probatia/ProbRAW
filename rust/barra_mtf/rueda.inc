// The measurement header moves between a fixed panel and a scroll area.
// Deliver wheel events via the window, after checking the actual hit target.
if(QDir(sample).exists(".qa-wheel")){
    require(testAttribute(Qt::WA_DontShowOnScreen) && QApplication::platformName()=="offscreen","Solo prueba aislada");
    QApplication::setActiveWindow(this);
    tabs->setCurrentIndex(1);
    right->setCurrentIndex(2);
    settle();
    QJsonArray rows;
    for(int height:{700,768,810,858,890,930,1020}){
        resize(1440,height);
        settle();
        for(auto *spin:{detail.mmX,detail.mmY,detail.pitch}){
            QScrollArea *area=nullptr;
            for(auto *node=spin->parentWidget();node;node=node->parentWidget())
                if((area=qobject_cast<QScrollArea*>(node)))break;
            for(bool focus:{false,true})for(bool center:{false,true}){
                spin->setValue(4.);
                if(focus)spin->setFocus(Qt::TabFocusReason);
                else right->tabBar()->setFocus(Qt::TabFocusReason);
                if(area)area->ensureWidgetVisible(spin);
                settle();
                auto point=spin->mapTo(this,center?spin->rect().center():QPoint(spin->width()-8,8));
                auto *hit=childAt(point);
                auto *scroll=area?area->verticalScrollBar():nullptr;
                const int before=scroll?scroll->value():-1;
                const auto original=spin->value();
                const bool focused=spin->hasFocus();
                const auto global=mapToGlobal(point);
                QWheelEvent wheel(point,global,QPoint(),QPoint(0,120),
                    Qt::NoButton,Qt::NoModifier,Qt::NoScrollPhase,false);
                QApplication::sendEvent(windowHandle(),&wheel);
                settle();
                rows.append(QJsonObject{
                    {"height",height},{"name",spin->accessibleName()},{"focus",focused},{"center",center},
                    {"hit",hit==spin || spin->isAncestorOf(hit)},{"before",original},{"after",spin->value()},
                    {"scroll",before},{"end",scroll?scroll->value():-1},{"plot",detail.tabs->height()}
                });
            }
            spin->setValue(0.);
        }
    }
    QFile data(dir.filePath("states.json"));
    require(data.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Ya existe la salida");
    data.write(QJsonDocument(rows).toJson());
    return;
}
