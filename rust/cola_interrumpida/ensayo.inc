    // While the event loop is held between scheduler ticks, the actual
    // workers run. Cancel before the UI accepts the next completion.
    require(root.exists(".qa-interrumpir") && testAttribute(Qt::WA_DontShowOnScreen),
            "Se requiere una carpeta temporal y la ventana fuera de pantalla");
    auto closeAllowed=[&]{
        QCloseEvent event;
        QCoreApplication::sendEvent(this,&event);
        return event.isAccepted();
    };
    auto record=[&](const QString &key){
        snapshot(key);
        QJsonObject frame=states[key].toObject();
        frame["controls"]=QJsonArray{tabs->isTabEnabled(0),tabs->isTabEnabled(1),
            menuBar()->isEnabled(),batch.process->isEnabled(),batch.clear->isEnabled(),
            batch.remove->isEnabled(),batch.add->isEnabled()};
        frame["button"]=batch.process->text();
        frame["running"]=batchRow>=0;
        frame["page"]=tabs->currentIndex();
        states[key]=frame;
    };
    const bool resume=root.exists(".qa-resume");
    const bool cancel=root.exists(".qa-cancel") && !resume;
    if(resume){
        require(session.recent->count()==1 && !session.recent->currentData().toString().isEmpty(),
                "No se recuperó la sesión reciente");
        session.openRecent->click();
        require(QDir(sessionRoot)==root,"Sesión reciente no recuperada");
    }else activate(root.absolutePath(),false);
    tabs->setCurrentIndex(2);
    record(resume?"reabrir":"inicio");
    if(cancel){
        auto stop=[&](QString key,int launches){
            steps={};
            batch.process->click();
            require(batchRow==0,"No se inició la cola");
            timer.stop();
            for(int i=0;i<launches;++i)nextRow();
            states[key+"-cierre"]=closeAllowed();
            record(key+"-antes");
            batch.process->click();
            require(cancelBatch,"Botón de cancelación inactivo");
            states[key+"-cerrando"]=closeAllowed();
            record(key+"-espera");
            timer.start();
            QElapsedTimer watch;watch.start();
            while(batchRow>=0 && watch.elapsed()<100000){
                QCoreApplication::processEvents();
                QThread::msleep(5);
            }
            require(batchRow<0,"Tiempo de espera superado");
            states[key+"-progress"]=steps;
            record(key);
        };
        stop("cero",0);
        stop("parar",2);
    }else{
        run("mixta");
        record("resultado");
        run("errores");
        int broken=-1;
        for(int i=0;i<queue->rowCount();++i)
            if(queue->item(i,0)->text().endsWith("02-rota.jpg"))broken=i;
        require(broken>=0,"No se conservó la entrada dañada");
        queue->selectRow(broken);
        batch.remove->click();
        run("invalida");
        require(QFile::copy(root.filePath("copia.tiff"),root.filePath("01_ORG/03-ausente.tiff")),"Reparación");
        run("reparada");
        run("vacia");
    }
    states["fin-cierre"]=closeAllowed();
    disconnect(changed);
    answer.stop();
    QFile out(dir.filePath("rust.json"));
    require(out.open(QIODevice::NewOnly|QIODevice::WriteOnly),"Informe repetido");
    out.write(QJsonDocument(states).toJson());
    return;
}
