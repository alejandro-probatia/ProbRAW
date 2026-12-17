    // A one-shot batch leaves the persistent queue and the current tab alone.
    QStringList directSources,applyAfterRead;
    void applyToFiles(bool whole){
        require(batchRow<0 && !exporting && !buildingICC && !buildingCache && pending.isEmpty(),"Hay una tarea en curso.");
        QStringList selected;
        if(whole){
            const auto directory=QDir::fromNativeSeparators(batchInput->text().trimmed());
            const QDir folder(directory.isEmpty()?".":directory);
            if(!folder.exists()){
                QMessageBox::information(this,"Info","Directorio inválido: "+QDir::toNativeSeparators(directory));
                return;
            }
            for(const auto &file:folder.entryInfoList(imageFilters,QDir::Files|QDir::Hidden,QDir::NoSort)){
                if(file.isFile())selected<<file.absoluteFilePath();
            }
        }else{
            auto *active=files->currentItem();
            const auto previous=active?active->data(Qt::UserRole).toString():QString();
            for(const auto &path:selectedPaths())
                if(QFileInfo(path).isFile())selected<<path;
            // A move after selection can also change the RAW sidecar. Bind
            // the recovered controls before Rust snapshots the batch.
            if(active && active->isSelected() && previous!=active->data(Qt::UserRole).toString()){
                editor.select_controls(bytes(active->data(Qt::UserRole).toString()));
                stripChanged();
            }
        }
        if(selected.isEmpty()){
            QMessageBox::information(this,"Info",whole?"No hay RAW/imagenes compatibles en el directorio.":
                                     "Selecciona uno o más archivos para el lote.");
            return;
        }
        QString output=batchOutput->text().trimmed();
        if(output.isEmpty()){
            output=QDir::toNativeSeparators(QDir(sessionRoot.isEmpty()?QDir::currentPath():sessionRoot).absoluteFilePath("02_DRV"));
            batchOutput->setText(output);
        }
        rust::Vec<rust::String> paths;
        for(const auto &path:selected)paths.push_back(bytes(QDir::toNativeSeparators(path)));
        const DirectOptions options{bytes(QDir::toNativeSeparators(output)),
            bytes(decode.compression->currentData().toString()),decode.workers->value(),
            batchAdjust->isChecked(),bytes(referencePath->text())};
        const auto sorted=editor.start_direct(std::move(paths),whole,options,profileSetup());
        directSources.clear();
        for(const auto &src:sorted)directSources.append(text(src));
        batchRow=0;
        cancelBatch=false;
        rowRunning=false;
        menuBar()->setEnabled(false);
        // Qt would synthesize sliderReleased on disable, splitting the
        // gesture at the shortcut instead of the actual pointer release.
        QSlider *held=nullptr;
        for(auto *slider:centralWidget()->findChildren<QSlider*>())
            if(slider->isSliderDown()){held=slider;break;}
        if(held)connect(held,&QSlider::sliderReleased,this,[this]{
            if(!directSources.isEmpty())centralWidget()->setEnabled(false);
        },Qt::SingleShotConnection);
        else centralWidget()->setEnabled(false);
        batch.begin(progress,whole?"Lote desde directorio":"Lote desde selección");
        statusBar()->showMessage(batch.activity->text(),8000);
        timer.start();
    }

    void endDirect(){
        const auto result=editor.direct_report();
        const auto reportText=text(result.payload);
        const auto payload=QJsonDocument::fromJson(reportText.toUtf8()).object();
        const int outputs=int(payload["outputs"].toArray().size());
        const int errors=int(payload["errors"].toArray().size());
        require(outputs+errors==directSources.size(),"El informe del lote está incompleto");
        exportLog->setPlainText(reportText);
        logPreview(QString("Lote finalizado: %1/%2 completados (%3 errores)").arg(outputs).arg(directSources.size()).arg(errors));
        QString rendered;
        if(loaded && !editor.selecting() && QDir::match(rawFilters,QFileInfo(current).fileName())){
            for(const auto &entry:payload["outputs"].toArray()){
                const auto row=entry.toObject();
                if(QFileInfo(row["source"].toString())==QFileInfo(current)){
                    rendered=QFileInfo(row["output"].toString()).fileName();
                    break;
                }
            }
        }
        bool cached=false;
        if(!rendered.isEmpty()){
            cached=editor.sync_direct();
            historySource=false;
            refreshedPreview=true;
            logPreview("Mochila ProbRAW aplicada: "+QFileInfo(current).fileName()+".probraw.json");
            logPreview("Vista sincronizada con el TIFF renderizado por lote: "+rendered);
        }
        if(!sessionRoot.isEmpty()){
            editor.save_session(bytes(session.name->text()),bytes(session.light->text()),bytes(session.capture->text()),projectChanges());
            savedProject=projectFields();
            refreshStats();
        }
        refreshMarkers();
        releaseQueue();
        presentBatch(result);
        if(editor.selecting()){
            // Finish loading the selected image with its newly written sidecar.
            selectedBatchStatus=statusBar()->currentMessage();
            selectionDelay.start();
            return;
        }
        if(rendered.isEmpty())return;
        if(cached){
            logPreview("Vista previa cargada desde caché: "+QFileInfo(current).fileName());
            rememberZoom();
            restorePhoto();
            restore(editor.settings());
            previousTime=progress.last->text();
            previousStatus=statusBar()->currentMessage();
            comparisonOnly=true;
        }else{
            reloadingOutput=rendered;
            openImage(current);
        }
    }

    void nextDirect(const RowEvent &event){
        if(event.stage<0){endDirect();return;}
        const QString message=event.stage==5?"Leyendo imagen":
            event.stage==35?"Aplicando ajustes":event.stage==70?"Escribiendo TIFF":
            event.error.empty()?QString("Completado"):text(event.error);
        batch.updateProgress(progress,directSources.at(event.index),event.stage,message);
        if(event.stage==100)++batchRow;
    }
