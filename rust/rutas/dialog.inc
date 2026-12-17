// Compiled into an isolated offscreen copy only.
{
    QDir root(sample);
    require(QApplication::platformName()=="offscreen" && root.exists(".qa-rutas"),"Se requiere el proyecto sintético");
    const QJsonObject local{{"C2PA_TIMESTAMP_URL","http://127.0.0.1:1/stamp"}};
    configure(QJsonDocument(local).toJson(QJsonDocument::Compact).toStdString(),"","");
    QFile file(root.filePath(".qa-rutas"));
    require(file.open(QIODevice::ReadOnly),"Falta el plan");
    const auto plan=QJsonDocument::fromJson(file.readAll()).array();
    QJsonObject states;
    QJsonArray prompts;
    QTimer answer;
    connect(&answer,&QTimer::timeout,this,[&]{
        if(auto *box=qobject_cast<QMessageBox*>(QApplication::activeModalWidget())){
            prompts.append(QJsonArray{box->windowTitle(),box->text()});
            if(auto *btn=box->button(QMessageBox::Yes))btn->click();else box->accept();
        }
    });
    answer.start(35);
    hide();
    setAttribute(Qt::WA_DontShowOnScreen,false);
    show();
    activateWindow();
    QCoreApplication::processEvents();
    activate(root.absolutePath(),false);
    tabs->setCurrentIndex(1);
    QAction *applyKey=nullptr;
    for(auto *action:findChildren<QAction*>())
        if(action->text()=="Aplicar ajustes a selección")applyKey=action;
    require(applyKey && applyKey->shortcut()==QKeySequence("Ctrl+R"),"Falta Ctrl+R");
    int activations=0;
    auto observed=connect(applyKey,&QAction::triggered,this,[&]{++activations;});
    auto idle=[&]{
        QElapsedTimer clock;
        clock.start();
        do {
            QCoreApplication::processEvents();
            QThread::msleep(10);
        }while((clock.elapsed()<485 || batchRow>=0 || !pending.isEmpty() || rendering
            || editor.decoding() || selectionDelay.isActive() || thumbnails.activeThreadCount() || autosave.isActive())
            && clock.elapsed()<80000);
        require(clock.elapsed()<80000,"No ha terminado la carga");
    };
    auto relative=[&](const QString &s){return s.isEmpty()?QString():root.relativeFilePath(s);};
    idle();
    for(const auto &r:plan){
        const auto spec=r.toObject();
        auto label=spec["name"].toString(),action=spec["action"].toString();
        const auto old=spec["old"].toString(),dest=spec["dest"].toString();
        setDirectory(root.filePath(old),true);
        activateWindow();
        files->setFocus();
        idle();
        const auto entryCount=files->count();
        require(entryCount>0,"Faltan miniaturas");
        if(action=="multi"){
            files->setCurrentRow(0,QItemSelectionModel::ClearAndSelect);
            files->item(1)->setSelected(true);
            idle();
        }
        prompts={};
        if(spec["move"].toBool()){
            require(!root.exists(dest) && root.rename(old,dest),"No se pudo simular el traslado de la carpeta");
        }
        const int prior=activations;
        bool during=false;
        if(action=="reload"){
            browseDirectory(root.filePath(old),true);
        }else if(action!="multi" && action!="none"){
            files->setCurrentRow(0,QItemSelectionModel::ClearAndSelect);
        }
        const bool testRead=action=="reading" || action=="switch" || action=="failure";
        if(testRead){
            selectionDelay.stop();
            const auto path=files->item(0)->data(Qt::UserRole).toString();
            openImage(path,{},true);
            during=readingStrip && !pending.isEmpty();
        }
        const bool waiting=selectionDelay.isActive();
        int keyboard=0;
        if(action=="multi" || action=="quick" || action=="none" || testRead || action=="again"){
            if(action=="again")idle();
            QKeyEvent down(QEvent::KeyPress,Qt::Key_R,Qt::ControlModifier,"r");
            QKeyEvent up(QEvent::KeyRelease,Qt::Key_R,Qt::ControlModifier,"r");
            QApplication::sendEvent(files,&down);
            QApplication::sendEvent(files,&up);
            keyboard=activations-prior;
            if(!keyboard && !testRead)applyKey->trigger();
            if(action=="switch")files->setCurrentRow(1,QItemSelectionModel::ClearAndSelect);
        }
        idle();
        QJsonArray paths,tips;
        for(int i=0;i<files->count();++i){
            auto *item=files->item(i);
            paths.append(relative(item->data(Qt::UserRole).toString()));
            tips.append(relative(item->toolTip()));
        }
        auto *cur=files->currentItem();
        const auto currentPath=cur && cur->isSelected()?cur->data(Qt::UserRole).toString():QString();
        QJsonObject out{{"active",loaded?relative(current):QString()},{"selected",relative(currentPath)},
            {"paths",paths},{"tips",tips},{"folder",relative(folder->toolTip())},
            {"prompts",prompts},{"count",entryCount},{"key",keyboard},{"triggered",activations-prior},
            {"read",during},{"waiting",waiting},{"queue",queue->rowCount()}};
        if(loaded && !viewer->result().isNull())
            require(viewer->result().save(dir.filePath(label+".png")),"No se pudo guardar el visor");
        out["report"]=exportLog->toPlainText();
        out["focused"]=isActiveWindow();
        states[label]=out;
        releaseSelection();
    }
    disconnect(observed);
    answer.stop();
    QFile result(dir.filePath("rust.json"));
    require(result.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Resultado anterior");
    result.write(QJsonDocument(states).toJson());
    return;
}
