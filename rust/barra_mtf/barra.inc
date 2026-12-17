// Runs in a disposable offscreen copy. No user settings or documents.
if(QDir(sample).exists(".qa-buttons")){
    require(testAttribute(Qt::WA_DontShowOnScreen) && QApplication::platformName()=="offscreen","Solo en prueba aislada");
    QApplication::setActiveWindow(this);
    tabs->setCurrentIndex(1);
    right->setCurrentIndex(2);
    resize(1800,1020);
    settle();
    detail.actions[2]->setFocus(Qt::TabFocusReason);
    auto tab=[&](bool back){
        auto *current=QApplication::focusWidget();
        require(current,"Sin foco");
        for(auto type:{QEvent::KeyPress,QEvent::KeyRelease}){
            QKeyEvent key(type,back?Qt::Key_Backtab:Qt::Key_Tab,back?Qt::ShiftModifier:Qt::NoModifier);
            QApplication::sendEvent(current,&key);
        }
        QCoreApplication::processEvents();
    };
    QJsonArray series;
    for(int width:{370,280,320,360,371,380,420,520,680,930,370}){
        split->setSizes({260,split->width()-260-width-2*split->handleWidth(),width});
        settle();
        bool kept=detail.actions[2]->hasFocus();
        detail.actions[0]->setFocus(Qt::TabFocusReason);
        QJsonArray buttons;
        auto *bar=detail.actions.first()->parentWidget();
        const QString name=QString("barra-%1.png").arg(series.size());
        require(bar->grab().save(dir.filePath(name)),"Sin imagen");
        for(int i=0;i<detail.actions.size();++i){
            auto *b=detail.actions[i];
            const auto g=b->geometry();
            const auto center=b->mapTo(this,b->rect().center());
            buttons.append(QJsonObject{
                {"name",b->text()},{"accessible",b->accessibleName()},{"tip",b->toolTip()},
                {"full",b->sizeHint().width()},{"minimum",b->minimumSizeHint().width()},
                {"box",QJsonArray{g.x(),g.y(),g.width(),g.height()}},{"visible",b->visibleRegion().contains(b->rect())},
                {"active",b->isEnabled() && b->isVisible()},{"hit",childAt(center)==b},{"focus",b->hasFocus()}
            });
            if(i+1<detail.actions.size())tab(false);
        }
        bool backwards=true;
        for(int i=detail.actions.size()-1;i>0;--i){
            tab(true);
            backwards &= detail.actions[i-1]->hasFocus();
        }
        series.append(QJsonObject{{"requested",width},{"width",bar->width()},{"height",bar->height()},
            {"plot",detail.tabs->height()},{"scale",devicePixelRatioF()},{"file",name},
            {"buttons",buttons},{"kept",kept},{"back",backwards}});
        detail.actions[2]->setFocus(Qt::TabFocusReason);
    }
    QFile data(dir.filePath("states.json"));
    require(data.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Ya existe la salida");
    data.write(QJsonDocument(series).toJson());
    return;
}
