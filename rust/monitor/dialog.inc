// Only compiled into a disposable offscreen test copy.
{
    const QDir root(sample);
    require(root.exists(".qa-monitor") && QApplication::platformName()=="offscreen",
            "El controlador solo funciona en el entorno de prueba");
    const QJsonObject local{{"C2PA_TIMESTAMP_URL","http://127.0.0.1:1/stamp"}};
    configure(QJsonDocument(local).toJson(QJsonDocument::Compact).toStdString(),"","");
    QJsonObject states;
    QJsonArray prompts,steps;
    auto values=[](QTableWidget *table) {
        QJsonArray rows;
        for(int i=0;i<table->rowCount();++i){
            QJsonArray row;
            for(int j=0;j<table->columnCount();++j){
                if(auto *p=qobject_cast<QProgressBar*>(table->cellWidget(i,j)))row.append(QJsonArray{p->value(),p->text()});
                else row.append(table->item(i,j)->text());
            }
            rows.append(row);
        }
        return rows;
    };
    QTimer answer;
    connect(&answer,&QTimer::timeout,this,[&]{
        if(auto *box=qobject_cast<QMessageBox*>(QApplication::activeModalWidget())){
            prompts.append(QJsonArray{box->windowTitle(),box->text()});
            auto *btn=box->button(QMessageBox::Yes);
            if(btn)btn->click();else box->accept();
        }
    });
    answer.start(50);
    auto snapshot=[&](QString label){
        settle();
        QFile sessionFile(root.filePath("00_configuraciones/session.json"));
        require(sessionFile.open(QIODevice::ReadOnly),"Falta la sesión");
        auto saved=QJsonDocument::fromJson(sessionFile.readAll()).object();
        states[label]=QJsonObject{
            {"queue",values(queue)},{"tasks",values(batch.tasks)},{"activity",batch.activity->text()},
            {"status",statusBar()->currentMessage()},{"summary",batch.status->text()},
            {"log",batch.log->toPlainText()},{"monitor",QJsonArray{batch.progress->maximum(),batch.progress->value()}},
            {"global",QJsonArray{progress.status->text(),progress.time->text(),progress.phase->text(),
                                progress.bar->maximum(),progress.bar->value()}},
            {"session",saved["queue"]},{"count",session.counts[5]->text()},{"prompts",prompts}};
        require(grab().save(dir.filePath("rust-"+label+".png")),"Captura no disponible");
        prompts=QJsonArray();
    };
    auto changed=connect(queue,&QTableWidget::cellChanged,this,[&](int row,int column){
        if(column!=5 || !queue->item(row,2) || !queue->item(row,5))return;
        auto *bar=qobject_cast<QProgressBar*>(queue->cellWidget(row,3));
        if(!bar)return;
        steps.append(QJsonArray{row,queue->item(row,2)->text(),bar->value(),bar->text(),
            queue->item(row,5)->text(),batch.progress->value(),progress.phase->text(),batch.activity->text()});
    });
    auto run=[&](QString label){
        steps=QJsonArray();
        batch.process->click();
        QElapsedTimer watch;
        watch.start();
        while(batchRow>=0 && watch.elapsed()<100000){
            QCoreApplication::processEvents();
            QThread::msleep(5);
        }
        require(batchRow<0,"Tiempo de cola agotado");
        states[label+"-progress"]=steps;
        snapshot(label);
    };
    if(root.exists(".qa-cancel")){
        const bool resume=root.exists(".qa-resume");
        if(resume){
            require(session.recent->count()==1 && !session.recent->currentData().toString().isEmpty(),
                    "No se recuperó la sesión reciente en el segundo proceso");
            session.openRecent->click();
            require(QDir(sessionRoot)==root,"Sesión reciente no recuperada");
        }else activate(root.absolutePath(),false);
        tabs->setCurrentIndex(2);
        snapshot(resume?"reabrir":"antes");
        batch.process->click();
        QElapsedTimer watch;
        watch.start();
        bool cancelled=false;
        while(batchRow>=0 && watch.elapsed()<100000){
            QCoreApplication::processEvents();
            if(!resume && rowRunning && !cancelled){
                batch.process->click();
                cancelled=true;
            }
            QThread::msleep(5);
        }
        require(batchRow<0 && completed.size()==1,"No terminó el revelado pendiente");
        require(resume || cancelled,"No se solicitó la cancelación en curso");
        snapshot(resume?"terminar":"cancelar");
        states["progress"]=steps;
        disconnect(changed);
        answer.stop();
        QFile out(dir.filePath("rust.json"));
        require(out.open(QIODevice::NewOnly|QIODevice::WriteOnly),"Informe repetido");
        out.write(QJsonDocument(states).toJson());
        return;
    }
    activate(root.absolutePath(),false);
    tabs->setCurrentIndex(2);
    snapshot("inicio");
    run("mixta");
    for(int i=0;i<28 && progress.showingResult();++i)settle();
    snapshot("reposo");
    activate(root.absolutePath(),false);
    tabs->setCurrentIndex(2);
    snapshot("recuperada");
    int broken=-1;
    for(int i=0;i<queue->rowCount();++i)
        if(queue->item(i,0)->text().endsWith("02-rota.jpg"))broken=i;
    require(broken>=0,"Ha desaparecido la entrada dañada");
    queue->selectRow(broken);
    batch.remove->click();
    require(QFile::copy(root.filePath("copia.png"),root.filePath("01_ORG/03-nueva.png")),"Reparación");
    run("reintento");
    for(int i=0;i<28 && progress.showingResult();++i)settle();
    run("invalida");
    batch.clear->click();
    snapshot("limpia");
    run("vacia");
    disconnect(changed);
    answer.stop();
    QFile out(dir.filePath("rust.json"));
    require(out.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Informe repetido");
    out.write(QJsonDocument(states).toJson());
    return;
}
