    // Linked only into the offscreen test copy.
    require(root.exists(".qa-interrumpir") && testAttribute(Qt::WA_DontShowOnScreen),
            "Falta la sesión de prueba");
    QFile plan(root.filePath(".qa-ventana"));
    require(plan.open(QIODevice::ReadOnly),"Plan ausente");
    const auto test=QString::fromUtf8(plan.readAll()).trimmed();
    plan.close();
    auto report=[&]{
        QFile output(dir.filePath("rust.json"));
        require(output.open(QIODevice::NewOnly|QIODevice::WriteOnly),"Informe repetido");
        const auto body=QJsonDocument(states).toJson();
        require(output.write(body)==body.size() && output.flush(),"Informe incompleto");
        output.close();
    };
    const bool resume=root.exists(".qa-resume");
    if(resume){
        require(session.recent->count()==1 && !session.recent->currentData().toString().isEmpty(),
                "Sesión reciente no recuperada");
        session.openRecent->click();
        require(QDir(sessionRoot)==root,"Sesión reciente equivocada");
    }else activate(root.absolutePath(),false);
    tabs->setCurrentIndex(2);
    snapshot("inicio");
    auto usable=[&]{return menuBar()->isEnabled() && tabs->isTabEnabled(0)
        && tabs->isTabEnabled(1) && batch.process->isEnabled()
        && batch.remove->isEnabled() && batch.clear->isEnabled() && batchRow<0;};
    states["disponible"]=usable();
    if(resume && test=="directorio")batchOutput->setText(root.filePath("02_DRV"));
    if(resume || test=="normal"){
        run("final");
        states["libre"]=usable();
        states["registro"]=exportLog->toPlainText();
        report();
        return;
    }
    const auto blocked=root.filePath("02_DRV/ocupado");
    if(test=="directorio"){
        QFile foreign(blocked);
        require(foreign.open(QIODevice::NewOnly|QIODevice::WriteOnly) && foreign.write("propio")==6,
                "Fallo al crear el obstáculo de control");
        foreign.close();
        batchOutput->setText(blocked+"/lote");
    }
    steps={};
    batch.process->click();
    require(batchRow==0,"No se inició la cola");
    timer.stop();
    if(test=="bloqueo" || test=="directorio" || test=="espacio" || test=="sesion"){
        FILE *reader=nullptr;
        if(test=="bloqueo"){
            reader=_wfopen(root.filePath("00_configuraciones/session.json").toStdWString().c_str(),L"rb");
            require(reader!=nullptr,"No se ha podido abrir el lector de prueba");
        }
        timer.start();
        QElapsedTimer clock;
        clock.start();
        while(batchRow>=0 && clock.elapsed()<80000){
            QCoreApplication::processEvents();
            QThread::msleep(5);
        }
        if(reader)fclose(reader);
        require(batchRow<0,"Tarea sin finalizar");
        states["final-progress"]=steps;
        snapshot("final");
        states["libre"]=usable();
        states["registro"]=exportLog->toPlainText();
        if(test=="directorio"){
            QFile foreign(blocked);
            require(foreign.open(QIODevice::ReadOnly) && foreign.readAll()=="propio","Se perdió el archivo ajeno");
            foreign.close();
            batchOutput->setText(root.filePath("02_DRV"));
        }
        report();
        return;
    }
    require(test=="antes" || test=="despues" || test=="falta" || test=="cambiada"
        || test=="segunda" || test=="todas" || test=="raw" || test=="perfil"
        || test=="firma" || test=="completa" || test=="paralelo","Plan desconocido");
    QElapsedTimer clock;
    clock.start();
    if(test=="antes" || test=="paralelo"){
        nextRow();
        if(test=="paralelo")nextRow();
        const QString path=root.filePath("02_DRV/01-azul_v002.tiff");
        while(!QFileInfo::exists(path) && clock.elapsed()<50000)QThread::msleep(5);
        require(QFileInfo::exists(path) && QFileInfo::exists(path+".probraw.proof.json"),"Falta la salida");
        if(test=="paralelo"){
            const auto other=root.filePath("02_DRV/05-verde.tiff");
            while(!QFileInfo::exists(other) && clock.elapsed()<20000)QThread::msleep(5);
            require(QFileInfo::exists(other),"Segundo trabajo no lanzado");
        }
        QThread::msleep(250);
    }else{
        const int rows=test=="segunda"?2:test=="todas"?4:test=="completa"?3:1;
        while(batchRow>=0 && batchRow<rows && clock.elapsed()<50000){
            nextRow();
            QThread::msleep(5);
        }
        require(batchRow==rows,"No se alcanzó el límite de filas");
    }
    states["final-progress"]=steps;
    states["completedRows"]=batchRow;
    states["rawTable"]=values(queue);
    report();
    // Do not call closeEvent or any Qt/Rust cleanup code.
    std::_Exit(77);
}
