// Instrumented copy only. Run with generated files, the offscreen backend and a private home.
{
    const QDir root(sample);
    require(root.exists(".qa-monitor") && root.exists(".recortes") &&
        QApplication::platformName()=="offscreen" && testAttribute(Qt::WA_DontShowOnScreen),"Solo en el ensayo 1:1");
    QFile plan(root.filePath(".recortes"));
    require(plan.open(QIODevice::ReadOnly),"Falta la secuencia");
    resize(1800,1080);
    const QJsonObject local{{"C2PA_TIMESTAMP_URL","http://127.0.0.1:1/stamp"}};
    configure(QJsonDocument(local).toJson(QJsonDocument::Compact).toStdString(),"","");
    QTimer answer;
    QJsonArray prompts;
    connect(&answer,&QTimer::timeout,this,[&]{
        if(auto *box=qobject_cast<QMessageBox*>(QApplication::activeModalWidget())){
            prompts.append(QJsonArray{box->windowTitle(),box->text()});
            auto *btn=box->button(QMessageBox::Yes);
            if(btn)btn->click();else box->accept();
        }
    });
    answer.start(50);
    activate(root.absolutePath(),false);
    setDirectory(root.filePath("01_ORG"),true);
    tabs->setCurrentIndex(1);
    right->setCurrentIndex(0);
    left->setCurrentIndex(0);
    auto wait=[&](int delay){
        QElapsedTimer watch;
        watch.start();
        do {
            QCoreApplication::processEvents();
            QThread::msleep(7);
        }while((watch.elapsed()<delay || batchRow>=0 || !pending.isEmpty() || rendering || editor.decoding() ||
            thumbnails.activeThreadCount() || selectionDelay.isActive() || autosave.isActive() ||
            detailDelay.isActive() || progress.showingResult()) && watch.elapsed()<65000);
        require(watch.elapsed()<65000,"Se agotó la espera del visor");
    };
    overlay->setChecked(false); // Measure the photograph without clipping colours.
    const auto buttons=toolbar->findChildren<QToolButton*>();
    require(buttons.size()==14,"Falta la barra");
    auto click=[&](int i){
        auto *button=buttons.at(i);
        const auto point=button->rect().center();
        auto *target=childAt(button->mapTo(this,point));
        require(target==button && button->isEnabled(),"Pulsación inaccesible");
        int fired=0;
        auto link=connect(button,&QToolButton::clicked,this,[&]{++fired;});
        for(auto event:{QEvent::MouseButtonPress,QEvent::MouseButtonRelease}){
            QMouseEvent mouse(event,point,button->mapToGlobal(point),Qt::LeftButton,
                event==QEvent::MouseButtonRelease?Qt::NoButton:Qt::LeftButton,Qt::NoModifier);
            QApplication::sendEvent(target,&mouse);
        }
        disconnect(link);
        require(fired==1,"El botón no recibió la pulsación");
    };
    auto openPhoto=[&](QString name){
        int target=-1;
        for(int i=0;i<files->count();++i)
            if(QFileInfo(files->item(i)->data(Qt::UserRole).toString()).fileName()==name)target=i;
        require(target>=0,"No se encontró la toma");
        files->setCurrentRow(target,QItemSelectionModel::ClearAndSelect);
        wait(700);
        require(loaded && QFileInfo(current).fileName()==name,"Sin imagen");
    };
    openPhoto("01_Muestra.dng");
    QAction *apply=nullptr;
    for(auto *action:findChildren<QAction*>())
        if(action->text()=="Aplicar ajustes a selección")apply=action;
    require(apply && apply->shortcut()==QKeySequence("Ctrl+R"),"Falta el atajo");
    QJsonObject states;
    for(const auto entry:QJsonDocument::fromJson(plan.readAll()).array()){
        const auto op=entry.toObject();
        const QString label=op["key"].toString();
        const auto command=op["op"].toString();
        if(command=="crop" || command=="level" || command=="vertical"){
            click(command=="crop"?8:command=="level"?10:11);
            wait(180);
            auto port=viewer->viewport();
            auto points=op["points"].toArray();
            const auto map=viewer->viewportTransform();
            const QPointF a=map.map(QPointF(points[0].toInt(),points[1].toInt()));
            const QPointF b=map.map(QPointF(points[2].toInt(),points[3].toInt()));
            auto send=[&](QEvent::Type kind,QPointF pt){
                require(port->rect().contains(pt.toPoint()),"Selección fuera del visor");
                const bool move=kind==QEvent::MouseMove;
                QMouseEvent e(kind,pt,port->mapToGlobal(pt),move?Qt::NoButton:Qt::LeftButton,
                    kind==QEvent::MouseButtonRelease?Qt::NoButton:Qt::LeftButton,Qt::NoModifier);
                QApplication::sendEvent(port,&e);
            };
            send(QEvent::MouseButtonPress,a);
            send(QEvent::MouseMove,b);
            send(QEvent::MouseButtonRelease,b);
        }else if(command=="undo")undoAction->trigger();
        else if(command=="redo")redoAction->trigger();
        else if(command=="reopen"){
            setDirectory(root.filePath("02_DRV"),true);
            openPhoto(op["file"].toString());
        }
        else if(command=="control")openPhoto("02_Azul.TIF");
        else if(command=="return")openPhoto("01_Muestra.dng");
        else if(command=="export")apply->trigger();
        else if(command=="click")click(op["id"].toInt());
        else require(command=="state","Acción inválida");
        wait(command=="export"?900:260);
        const auto view=QJsonDocument::fromJson(text(editor.photo_state()).toUtf8()).object();
        const auto rect=viewer->sceneRect();
        const auto trans=viewer->viewportTransform();
        const auto scale=viewer->viewport()->devicePixelRatioF();
        const auto r=trans.mapRect(rect);
        const auto size=viewer->result().size();
        QJsonObject state{{"geometry",view["render"].toObject()["geometry"]},
            {"image",QJsonArray{size.width(),size.height()}},{"file",QFileInfo(current).fileName()},
            {"scene",QJsonArray{rect.x(),rect.y(),rect.width(),rect.height()}},
            {"matrix",QJsonArray{trans.m11(),trans.m12(),trans.m21(),trans.m22()}},
            {"device",scale},{"physical",viewer->displayScale()},
            {"zoom",viewer->scaleText->text()},{"messages",prompts}};
        prompts=QJsonArray{};
        if(command=="export")state["report"]=exportLog->toPlainText();
        if(op["capture"].toBool()){
            const QRect area(qRound(r.x()*scale),qRound(r.y()*scale),qRound(r.width()*scale),qRound(r.height()*scale));
            const auto snap=viewer->viewport()->grab().toImage();
            require(snap.rect().contains(area),"Imagen fuera del visor");
            require(snap.copy(area).save(dir.filePath(label+"-viewer.png")),"Captura del recorte");
            require(viewer->result().save(dir.filePath(label+"-source.png")),"Referencia de pantalla");
        }
        states[label]=state;
        QFile progressFile(dir.filePath("estados.json"));
        require(progressFile.open(QIODevice::WriteOnly),"Registro de estados");
        progressFile.write(QJsonDocument(states).toJson());
    }
    answer.stop();
    QFile resultFile(dir.filePath("rust.json"));
    require(resultFile.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Ensayo repetido");
    resultFile.write(QJsonDocument(states).toJson());
    return;
}
