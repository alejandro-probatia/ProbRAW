{
    require(QDir(sample).exists(".qa-monitor") && QDir(sample).exists(".altura"),"Prueba de altura aislada");
    require(testAttribute(Qt::WA_DontShowOnScreen) && QApplication::platformName()=="offscreen","Solo fuera de pantalla");
    QJsonObject states;
    // Focus exists only inside this offscreen Qt process.
    QApplication::setActiveWindow(this);
    settle();
    require(QApplication::activeWindow()==this,"No hay foco de prueba");
    for(const auto dims:{QSize(1366,768),QSize(1280,700),QSize(1440,900)}){
        resize(dims);
        settle();
        QJsonObject views;
        auto inspect=[&](QString tag,QWidget *panel){
            views[tag]=QJsonArray{panel->width(),panel->height(),panel->minimumSizeHint().width(),panel->minimumSizeHint().height(),panel->minimumWidth(),panel->minimumHeight()};
        };
        auto capture=[&](QString tag){
            const auto name=QString("rust-%1-%2.png").arg(dims.height()).arg(tag);
            require(grab().save(dir.filePath(name)),"Captura");
        };
        auto reach=[&](QString name,QWidget *target){
            target->setFocus(Qt::TabFocusReason);
            settle();
            auto pt=target->rect().center();
            auto *child=childAt(target->mapTo(this,pt));
            const auto visible=target->visibleRegion().boundingRect();
            views[name]=QJsonArray{
                target->hasFocus() || target->isAncestorOf(QApplication::focusWidget()),
                child==target || target->isAncestorOf(child),
                visible.width(),visible.height(),target->width(),target->height()};
        };
        auto walk=[&](QString tag,QWidget *from,QWidget *to){
            from->setFocus(Qt::OtherFocusReason);
            QCoreApplication::processEvents();
            auto active=[]() -> QWidget * {return QApplication::focusWidget();};
            int jumps=0;
            while(active() && !to->hasFocus() && !to->isAncestorOf(active()) && jumps<120){
                QKeyEvent press(QEvent::KeyPress,Qt::Key_Tab,Qt::NoModifier);
                QApplication::sendEvent(active(),&press);
                if(active()){
                    QKeyEvent release(QEvent::KeyRelease,Qt::Key_Tab,Qt::NoModifier);
                    QApplication::sendEvent(active(),&release);
                }
                QCoreApplication::processEvents();
                ++jumps;
                if(from->hasFocus())break;
            }
            settle();
            auto *hit=childAt(to->mapTo(this,to->rect().center()));
            auto visible=to->visibleRegion().boundingRect();
            views[tag]=QJsonArray{to->hasFocus() || to->isAncestorOf(active()),hit==to || to->isAncestorOf(hit),
                visible.width(),visible.height(),to->width(),to->height()};
            views[tag+"Count"]=jumps;
        };
        tabs->setCurrentIndex(0);
        settle();
        inspect("window",this);
        inspect("session",tabs->widget(0));
        inspect("content",tabs);
        inspect("form",session.name->parentWidget()->parentWidget());
        inspect("center",centralWidget());
        capture("session");
        walk("pathsTab",session.root,session.directories[2]);
        reach("sessionBottom",session.directories[2]);
        capture("paths");
        reach("sessionTop",session.root);
        tabs->setCurrentIndex(1);
        settle();
        inspect("left",left);
        inspect("split",split);
        inspect("vertical",vertical);
        for(int i=0;i<analysisTabs->count();++i)inspect(QString("diagnosis-%1").arg(i),analysisTabs->widget(i));
        for(int i=0;i<left->count();++i)inspect(QString("left-%1").arg(i),left->widget(i));
        for(int i=0;i<right->count();++i){
            right->setCurrentIndex(i);
            settle();
            inspect(QString("right-%1").arg(i),right->widget(i));
            if(i==2){
                inspect("right",right);
                inspect("graph",detail.tabs);
                inspect("head",detail.tabs->parentWidget());
                inspect("top",detail.tabs->parentWidget()->parentWidget());
                capture("detail");
                reach("edgeButton",detail.actions[0]);
                walk("pitchTab",detail.actions[0],detail.pitch);
                reach("pixelPitch",detail.pitch);
                walk("lastTab",detail.pitch,detail.profiles.actions.last());
                reach("lastAction",detail.profiles.actions.last());
                capture("settings");
                reach("firstAction",detail.actions[0]);
            }
        }
        left->setCurrentIndex(1);
        analysisTabs->setCurrentIndex(3);
        settle();
        reach("picker",picker);
        capture("samples");
        QPushButton *clearSamples=nullptr;
        for(auto *button:analysisTabs->widget(3)->findChildren<QPushButton*>()){
            if(button->text()=="Limpiar tomas")clearSamples=button;
        }
        require(clearSamples,"Falta el botón de Muestras");
        reach("clearSamples",clearSamples);
        capture("samplesEnd");
        reach("returnPicker",picker);
        left->setCurrentIndex(0);
        analysisTabs->setCurrentIndex(0);
        tabs->setCurrentIndex(2);
        settle();
        inspect("queue",tabs->widget(2));
        inspect("final",this);
        capture("queue");
        states[QString::number(dims.height())]=views;
    }
    QFile outFile(dir.filePath("rust.json"));
    require(outFile.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
    outFile.write(QJsonDocument(states).toJson());
    return;
}
