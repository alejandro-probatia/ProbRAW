// Inserted only into a disposable desktop, before the first layout snapshot.
{
    const QDir root(sample);
    require(root.exists(".qa-monitor") && root.exists(".barra") && testAttribute(Qt::WA_DontShowOnScreen)
        && QApplication::platformName()=="offscreen","Solo en el ensayo de la barra");
    QApplication::setActiveWindow(this);
    QApplication::setCursorFlashTime(0);
    const auto tools=toolbar->findChildren<QToolButton*>();
    require(tools.size()==14,"Faltan controles del visor");
    resize(1800,1020);
    tabs->setCurrentIndex(1);
    right->setCurrentIndex(0);
    left->setCurrentIndex(0);
    settle();
    QFile plan(root.filePath(".barra"));
    require(plan.open(QIODevice::ReadOnly),"No se puede leer el plan");
    const auto tests=QJsonDocument::fromJson(plan.readAll()).array();
    QJsonObject data;
    auto facts=[&](QWidget *w){
        const auto p=w->mapTo(vertical,QPoint());
        const auto extent=w->visibleRegion().boundingRect();
        QJsonObject out{
            {"rect",QJsonArray{p.x(),p.y(),w->width(),w->height()}},
            {"visible",QJsonArray{extent.width(),extent.height()}},
            {"enabled",w->isEnabled()},
            {"min",w->minimumWidth()},
            {"hint",w->sizeHint().width()}
        };
        QJsonArray hits;
        for(int x:{3,w->width()/2,w->width()-4})
            for(int y:{3,w->height()/2,w->height()-4}){
                auto *child=childAt(w->mapTo(this,QPoint(x,y)));
                hits.append(child==w || w->isAncestorOf(child));
            }
        out["hits"]=hits;
        return out;
    };
    auto measure=[&](){
        QJsonArray buttons;
        for(auto *tool:tools){
            auto m=facts(tool);
            m["name"]=tool->accessibleName();
            m["icon"]=tool->iconSize().width();
            m["checked"]=tool->isChecked();
            buttons.append(m);
        }
        return QJsonObject{{"width",vertical->width()},{"bar",facts(toolbar)},{"tools",buttons},
            {"file",facts(selection)},{"zoom",facts(viewer->scaleText)},{"text",viewer->scaleText->text()},
            {"window",QJsonArray{width(),height()}}};
    };
    auto setWidth=[&](int requested){
        int side=split->width()-2*split->handleWidth()-requested-370;
        split->setSizes({side,requested,370});
        settle();
    };
    for(const auto &raw:tests){
        auto test=raw.toObject();
        const auto label=test["label"].toString();
        const int requested=test["width"].toInt();
        selection->setText(test["text"].toString());
        viewer->scaleText->setText(test["scale"].toString());
        setWidth(requested);
        auto view=measure();
        view["requested"]=requested;
        data[label]=view;
        if(test["capture"].toBool())require(grab().save(dir.filePath("rust-"+label+".png")),"Falta la captura");
    }
    QJsonObject keyboard;
    for(const int requested:{420,602,688}){
        setWidth(requested);
        QJsonArray traversal;
        tools[0]->setFocus(Qt::TabFocusReason);
        for(int i=0;i<14;++i){
            auto *button=tools[i];
            if(i){
                auto *prior=QApplication::focusWidget();
                if(prior){
                    QKeyEvent press(QEvent::KeyPress,Qt::Key_Tab,Qt::NoModifier);
                    QApplication::sendEvent(prior,&press);
                    if(auto *next=QApplication::focusWidget()){
                        QKeyEvent release(QEvent::KeyRelease,Qt::Key_Tab,Qt::NoModifier);
                        QApplication::sendEvent(next,&release);
                    }
                    QCoreApplication::processEvents();
                }
            }
            const auto b=facts(button);
            traversal.append(QJsonArray{button->hasFocus(),b["visible"],button->width(),button->height()});
        }
        keyboard[QString::number(requested)]=traversal;
    }
    // Trigger actual GUI actions, without calling the handlers or polling jobs
    // on behalf of the application. Only the failed baseline needs recovery.
    QJsonArray clicks;
    QJsonArray alerts;
    QTimer watcher;
    connect(&watcher,&QTimer::timeout,this,[&]{
        if(auto *box=qobject_cast<QMessageBox*>(QApplication::activeModalWidget())){
            alerts.append(box->text());
            box->reject();
        }
    });
    watcher.start(25);
    activate(root.absolutePath(),false);
    setDirectory(root.filePath("01_ORG"),true);
    auto idle=[&](){
        QElapsedTimer watch;
        watch.start();
        do {
            QCoreApplication::processEvents();
            QThread::msleep(5);
        }while((watch.elapsed()<200 || !pending.isEmpty() || rendering || timer.isActive() ||
              editor.decoding() || selectionDelay.isActive() || thumbnails.activeThreadCount() ||
              detailDelay.isActive()) && watch.elapsed()<45000);
        require(watch.elapsed()<45000,"Espera agotada en la barra");
    };
    auto selectPhoto=[&](QString name){
        for(int i=0;i<files->count();++i){
            if(QFileInfo(files->item(i)->data(Qt::UserRole).toString()).fileName()!=name)continue;
            files->setCurrentRow(i,QItemSelectionModel::ClearAndSelect);
            idle();
            require(loaded && QFileInfo(current).fileName()==name,"Sin foto");
            return;
        }
        throw std::runtime_error("Falta el original sintético");
    };
    auto press=[&](int index){
        auto *b=tools[index];
        const auto point=b->rect().center();
        auto *target=childAt(b->mapTo(this,point));
        require(target==b && b->isEnabled(),"Destino de pulsación incorrecto");
        QJsonObject item{{"button",index},{"width",vertical->width()},{"timer_before",timer.isActive()},
            {"height",toolbar->height()},{"visible",facts(b)["visible"]},{"size",QJsonArray{b->width(),b->height()}}};
        int fired=0;
        auto observer=connect(b,&QToolButton::clicked,this,[&]{++fired;});
        for(auto event:{QEvent::MouseButtonPress,QEvent::MouseButtonRelease}){
            QMouseEvent mouse(event,point,b->mapToGlobal(point),Qt::LeftButton,
                event==QEvent::MouseButtonRelease?Qt::NoButton:Qt::LeftButton,Qt::NoModifier);
            QApplication::sendEvent(target,&mouse);
        }
        disconnect(observer);
        item["fired"]=fired;
        item["pending"]=buildingCache;
        item["polling"]=timer.isActive();
        idle();
        if(buildingCache && !timer.isActive()){
            // Record a stalled worker before recovering this disposable copy.
            for(int i=0;i<10;++i)settle();
            item["stalled"]=buildingCache && !timer.isActive();
            item["disabled"]=!centralWidget()->isEnabled() && !menuBar()->isEnabled();
            for(int i=0;i<300 && buildingCache;++i){QThread::msleep(50);tick();}
        }
        item["width_after"]=vertical->width();
        item["dual"]=before->isVisible() && legend->isVisible();
        item["sides"]=left->isVisible() && right->isVisible();
        item["scale"]=viewer->scaleFactor();
        item["viewport"]=QJsonArray{viewer->viewport()->width(),viewer->viewport()->height()};
        item["pixels"]=QJsonArray{viewer->result().width(),viewer->result().height()};
        item["text"]=viewer->scaleText->text();
        item["rotation"]=visualSettings()["geometry"].toObject()["rotation_degrees"].toDouble();
        item["tool"]=viewer->tool;
        item["ready"]=!buildingCache && centralWidget()->isEnabled() && menuBar()->isEnabled();
        if(index>=12)item["status"]=statusBar()->currentMessage();
        clicks.append(item);
    };
    selectPhoto("Borde.tiff");
    for(int w:{420,602,688}){
        setWidth(w);
        for(int i:{0,0,1,1,5,2,3,4,5,6,7,8,8,9,9,10,11})press(i);
        QKeyEvent cancel(QEvent::KeyPress,Qt::Key_Escape,Qt::NoModifier);
        QApplication::sendEvent(viewer,&cancel);
    }
    press(12); // A TIFF cannot be cached as a RAW.
    selectPhoto("Carta.dng");
    for(int w:{420,602,688}){
        setWidth(w);
        press(12);
        press(13);
    }
    setDirectory(root.filePath("Mixta"),true);
    idle();
    press(13);
    press(13);
    watcher.stop();
    QJsonObject output{{"states",data},{"keyboard",keyboard},{"clicks",clicks},{"alerts",alerts}};
    QFile result(dir.filePath("rust.json"));
    require(result.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
    result.write(QJsonDocument(output).toJson());
    return;
}
