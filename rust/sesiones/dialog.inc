// Temporary test harness. Only the private copy built by configuracion/sonda.py runs it.
{
    const QDir root(sample);
    require(root.exists(".qa-session") && QApplication::platformName()=="offscreen",
            "Debe usarse una sesión de prueba fuera de pantalla");
    QJsonObject data;
    if(root.exists(".qa-tiff")){
        const QString url="http://127.0.0.1:1/stamp";
        const QJsonObject local{{"C2PA_TIMESTAMP_URL",url}};
        configure(QJsonDocument(local).toJson(QJsonDocument::Compact).toStdString(),"","");
        activate(root.absolutePath(),false);
        openImage(root.filePath("01_ORG/Test.TIF"));
        finishImage(true);
        while(rendering)paintFrame(true);
        settle();
        editor.flush_photo();
        batch.add->click();
        require(queue->rowCount()==1,"No se añadió la imagen");
        for(const auto &codec:QStringList{"none","zip","lzw","jpeg","zstd"}){
            for(int count:{1,3,0}){
                const auto key=codec+"-"+QString::number(count);
                const auto single=root.filePath("02_DRV/"+key+".tiff");
                const auto folder=root.filePath("02_DRV/"+key);
                tabs->setCurrentIndex(1);
                decode.compression->setCurrentIndex(decode.compression->findData(codec));
                require(decode.compression->currentData()==codec,"Falta una compresión");
                decode.workers->setValue(count);
                require(decode.workers->value()==count,"No se pudo cambiar el número de hilos");
                editor.start_derivative(bytes(single),bytes(decode.compression->currentData().toString()),decode.workers->value());
                require(!editor.finish_export(true).empty() && QFileInfo::exists(single),"Exportación simple");
                batchOutput->setText(folder);
                batch.process->click();
                require(batchRow>=0,"No se inició la cola");
                const int workers=batchThreads;
                // Changing the next export must not alter this queued job.
                decode.workers->setValue(7);
                decode.compression->setCurrentIndex(decode.compression->findData(codec=="none"?"zip":"none"));
                QElapsedTimer time;
                time.start();
                while(batchRow>=0 && time.elapsed()<90000){
                    QCoreApplication::processEvents();
                    QThread::msleep(10);
                }
                if(queue->item(0,2)->text()!="done")qInfo()<<queue->item(0,5)->text();
                require(batchRow<0 && completed.size()==1 && queue->item(0,2)->text()=="done","Cola incompleta");
                const QString path=completed.first().toObject()["output_tiff"].toString();
                require(QFileInfo::exists(path),"Falta el TIFF de la cola");
                data[key]=QJsonObject{{"single",single},{"batch",path},{"workers",workers}};
            }
        }
        QFile output(dir.filePath("rust.json"));
        require(output.open(QIODevice::NewOnly|QIODevice::WriteOnly),"Informe repetido");
        output.write(QJsonDocument(data).toJson());
        return;
    }
    auto read=[&](QString label) {
        settle();
        QJsonArray rows,choices,counts,recent;
        for(int i=0;i<queue->rowCount();++i){
            QJsonArray row;
            for(int col=0;col<6;++col){
                if(col==3)row.append(static_cast<QProgressBar*>(queue->cellWidget(i,col))->text());
                else row.append(queue->item(i,col)->text());
            }
            rows.append(row);
        }
        for(int i=0;i<decode.compression->count();++i)
            choices.append(QJsonArray{decode.compression->itemText(i),decode.compression->itemData(i).toString()});
        for(auto *count:session.counts)counts.append(count->text());
        for(int i=0;i<session.recent->count();++i)recent.append(session.recent->itemText(i));
        auto *output=findChild<QLineEdit*>("profileOutput");
        data[label]=QJsonObject{
            {"source",batchInput->text()},{"destination",batchOutput->text()},
            {"recipe",recipePath->text()},{"folder",folder->text()},
            {"charts",references->text()},{"selected",QJsonArray::fromStringList(selectedCharts)},
            {"icc",output->text()},{"apply",batchAdjust->isChecked()},
            {"list",choices},{"compression",decode.compression->currentData().toString()},
            {"threads",decode.workers->value()},{"editable",!decode.workers->isReadOnly()},
            {"help",decode.workers->toolTip()},{"status",statusBar()->currentMessage()},
            {"name",session.name->text()},{"recent",recent},{"active",session.active->text()},
            {"counts",counts},{"items",rows},{"total",batch.status->text()}};
        require(grab().save(dir.filePath("rust-"+label+".png")),"Captura no disponible");
    };
    activate(root.absolutePath(),false);
    read("abrir");
    tabs->setCurrentIndex(2);
    batch.raw->click();
    batch.raw->click();
    read("lista");
    tabs->setCurrentIndex(0);
    decode.compression->setCurrentIndex(decode.compression->findData("zip"));
    decode.workers->setValue(3);
    batchAdjust->setChecked(false);
    batchOutput->setText(QDir::toNativeSeparators(root.filePath("02_DRV/Exportar ñ")));
    session.capture->setText("Óptica D50 · segunda toma");
    session.save->click();
    read("guardar");
    activate(root.absolutePath(),false);
    read("recuperar");
    tabs->setCurrentIndex(2);
    read("cola");
    QFile output(dir.filePath("rust.json"));
    require(output.open(QIODevice::NewOnly|QIODevice::WriteOnly),"Informe repetido");
    output.write(QJsonDocument(data).toJson());
    return;
}
