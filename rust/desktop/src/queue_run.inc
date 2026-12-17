    rust::Vec<int32_t> rowIndices(const QList<int> &rows) const {
        rust::Vec<int32_t> selected;
        for(int row:rows)selected.push_back(row);
        return selected;
    }

    void markRowErrors(){
        // Progress lives in the view for this run, not in session.json.
        // On reopen the reference resets error progress to zero.
        for(int i=0;i<queue->rowCount();++i)
            if(queue->item(i,2)->text()=="error")
                queue->setCellWidget(i,3,ui::QueuePage::indicator("error",100));
    }

    void presentBatch(const BatchResult &result){
        const auto status=text(result.status);
        const auto detail=text(result.detail);
        const bool success=status=="Completado";
        const auto message=status+": "+(success?batch.label:detail);
        batch.finish(progress,status,detail);
        statusBar()->showMessage(message,8000);
        if(!success)logPreview(batch.label+" · "+message);
    }

    void processRows(QList<int> rows){
        if(rows.isEmpty()){
            QMessageBox::information(this,"Info","No hay elementos en cola.");
            return;
        }
        require(!sessionRoot.isEmpty(),"Abra primero una sesión.");
        require(batchRow<0 && !exporting && !buildingICC && !buildingCache && pending.isEmpty(),"Hay una tarea en curso.");
        editor.flush_photo();
        batchDir=QDir::fromNativeSeparators(batchOutput->text().trimmed());
        require(QDir::isAbsolutePath(batchDir),"Elija el directorio de salida.");
        try{
            showSession(text(editor.prepare_rows(rowIndices(rows),projectChanges(),bytes(referencePath->text()),profileSetup())),false);
        }catch(const std::exception &e){
            const auto reason=QString::fromUtf8(e.what());
            const QString title="Perfil de ajuste no válido";
            if(!reason.startsWith(title+"\n"))throw;
            QMessageBox::warning(this,title,reason.mid(title.size()+1));
            return;
        }
        savedProject=projectFields();
        markRowErrors();
        batchRows=rows;
        QList<int> ready;
        for(int row:rows)if(queue->item(row,2)->text()=="pending")ready.append(row);
        completed=QJsonArray();
        if(ready.isEmpty()){
            const auto result=editor.finish_queue(rowIndices(batchRows));
            batch.begin(progress);
            presentBatch(result);
            QMessageBox::information(this,"Info","No hay archivos válidos para procesar en la cola.");
            return;
        }
        applyRowAdjustments=batchAdjust->isChecked();
        batchCompression=decode.compression->currentData().toString();
        batchThreads=editor.start_queue(bytes(batchDir),bytes(batchCompression),decode.workers->value(),applyRowAdjustments);
        batchRow=0;
        cancelBatch=false;
        rowRunning=false;
        tabs->setCurrentIndex(2);
        for(int i=0;i<2;++i) tabs->setTabEnabled(i,false);
        menuBar()->setEnabled(false);
        for(auto *b:{batch.add,batch.raw,batch.remove,batch.assign,batch.clear})b->setEnabled(false);
        batch.process->setText("Cancelar tras esta imagen");
        batch.begin(progress);
        statusBar()->showMessage(batch.activity->text(),8000);
        for(int row:ready)batch.advance(progress,row,"queued",0,"En cola");
        timer.start();
    }

    void releaseQueue(){
        const auto recovered=text(editor.release_queue());
        batchRow=-1;
        rowRunning=false;
        for(int i=0;i<2;++i)tabs->setTabEnabled(i,true);
        menuBar()->setEnabled(true);
        if(!directSources.isEmpty()){
            directSources.clear();
            centralWidget()->setEnabled(true);
            return;
        }
        for(auto *b:{batch.add,batch.raw,batch.remove,batch.assign,batch.clear,batch.process})b->setEnabled(true);
        batch.process->setText("Revelar cola");
        if(!recovered.isEmpty()){
            showSession(recovered,false);
            logPreview(QJsonDocument::fromJson(recovered.toUtf8()).object()["recovery"].toString());
        }
    }
    void endRows(){
        const auto result=editor.finish_queue(rowIndices(batchRows));
        showSession(text(result.payload),false);
        markRowErrors();
        // Preserve the optional RAW audit manifest. A queue of rendered
        // images has individual TIFF + Proof pairs, as in the Python GUI.
        const bool audit=std::any_of(completed.cbegin(),completed.cend(),[](const QJsonValue &item){
            return item.toObject().contains("linear_audit_tiff");
        });
        if(audit){
            auto path=text(editor.save_manifest(bytes(batchDir),bytes(QString::fromUtf8(QJsonDocument(completed).toJson(QJsonDocument::Compact)))));
            exportLog->appendPlainText(path);
        }
        releaseQueue();
        presentBatch(result);
        refreshMarkers();
        refreshStats();
    }
    void nextRow(){
        batch.elapsed(progress);
        const auto event=editor.step_queue(cancelBatch);
        if(!event.stage)return;
        if(!directSources.isEmpty()){nextDirect(event);return;}
        if(event.stage<0){endRows();return;}
        const int row=event.index;
        if(event.stage==5){
            batch.advance(progress,row,"processing",5,"Leyendo imagen");
            rowRunning=true;
            return;
        }
        if(event.stage<100){
            batch.advance(progress,row,"processing",event.stage,event.stage==35?"Aplicando ajustes":"Escribiendo TIFF");
            return;
        }
        QString output;
        const QString error=text(event.error);
        if(error.isEmpty()){
            const auto entry=QJsonDocument::fromJson(text(event.record).toUtf8()).object();
            output=entry["output_tiff"].toString();
            require(!output.isEmpty(),"No se obtuvo el TIFF de salida.");
            completed.append(entry);
            exportLog->appendPlainText(output);
        }
        editor.finish_row(row,bytes(output),bytes(error));
        batch.advance(progress,row,error.isEmpty()?"done":"error",100,
                      error.isEmpty()?"Completado":error,output);
        ++batchRow;
    }
