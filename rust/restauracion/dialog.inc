// Available only in the offscreen test executable.
{
    QDir root(sample);
    QFile file(root.filePath(".qa-restauracion"));
    require(file.open(QIODevice::ReadOnly) && QApplication::platformName()=="offscreen","Falta el plan de prueba");
    auto plan=QJsonDocument::fromJson(file.readAll()).array();
    const QJsonObject local{{"C2PA_TIMESTAMP_URL","http://127.0.0.1:1/stamp"}};
    configure(QJsonDocument(local).toJson(QJsonDocument::Compact).toStdString(),"","");
    QJsonObject states;
    QJsonArray prompts;
    QTimer answer;
    connect(&answer,&QTimer::timeout,this,[&]{
        if(auto *box=qobject_cast<QMessageBox*>(QApplication::activeModalWidget())){
            prompts.append(QJsonArray{box->windowTitle(),box->text()});
            auto *btn=box->button(QMessageBox::Yes);
            if(btn)btn->click();else box->accept();
        }
    });
    answer.start(40);
    activate(root.absolutePath(),false);
    setDirectory(root.filePath("01_ORG"),true);
    tabs->setCurrentIndex(1);
    auto *applyKey=static_cast<QAction*>(nullptr);
    for(auto *action:findChildren<QAction*>())
        if(action->text()=="Aplicar ajustes a selección")applyKey=action;
    require(applyKey,"Falta Ctrl+R");
    auto idle=[&]{
        QElapsedTimer clock;
        clock.start();
        do {
            QCoreApplication::processEvents();
            QThread::msleep(10);
        }while((clock.elapsed()<500 || batchRow>=0 || !pending.isEmpty() || rendering
            || editor.decoding() || thumbnails.activeThreadCount() || autosave.isActive())
            && clock.elapsed()<65000);
        require(clock.elapsed()<65000,"La operación no terminó");
    };
    idle();
    for(const auto &row:plan){
        const auto args=row.toArray();
        auto label=args[0].toString(), action=args[1].toString(), value=args.at(2).toString();
        if(action=="select"){
            int i=0;
            while(i<files->count() && QFileInfo(files->item(i)->data(Qt::UserRole).toString()).fileName()!=value)++i;
            require(i<files->count(),"Foto no encontrada");
            files->setCurrentRow(i,QItemSelectionModel::ClearAndSelect);
        }else if(action=="recipe"){
            openRecipe(root.filePath(value));
        }else if(action=="fixed"){
            balance->setText(value);
            applyBalance->click();
        }else if(action=="undo" || action=="redo"){
            history(action=="redo");
        }else if(action=="export"){
            applyKey->trigger();
        }else throw std::runtime_error("Paso desconocido");
        idle();
        if(loaded && editor.is_overview()){refineSource();idle();}
        QJsonObject record{{"current",QFileInfo(current).fileName()},{"loaded",loaded},
            {"recipe",QJsonDocument::fromJson(text(editor.recipe_json()).toUtf8()).object()},
            {"cached",editor.preview_cached()},{"hint",balance->toolTip()},
            {"values",balance->text()},{"warning",notices->text()},{"prompts",prompts}};
        if (root.exists(".qa-error")) {
            record["error"]=batch.log->toPlainText().contains("Introduzca tres o cuatro multiplicadores positivos R, G, B, G");
            record["selection"]=files->currentItem()?QFileInfo(files->currentItem()->data(Qt::UserRole).toString()).fileName():QString();
        }
        if(loaded){
            auto image=viewer->result();
            require(!image.isNull() && image.save(dir.filePath(label+".png")),"Error al guardar vista");
        }
        states[label]=record;
        prompts=QJsonArray{};
    }
    answer.stop();
    QFile result(dir.filePath("rust.json"));
    require(result.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
    result.write(QJsonDocument(states).toJson());
    return;
}
