    QRect edgeRoi;
    QJsonObject measurement;
    QString measurementSource;
    QString measuredPath;
    QTimer mtfTimer,pitchTimer;
    QString pitchIdentity;
    std::optional<rust::Box<SensorProbe>> pitchReader;
    bool waitingForPitch=false,selectedWhileWaiting=false;

    void clearPitch(){
        pitchTimer.stop();
        pitchReader.reset();
        pitchIdentity.clear();
        waitingForPitch=selectedWhileWaiting=false;
        detail.setImage({},{});
    }
    void requestPitch(){
        if(pitchReader || detail.pitchResolved || detail.sensorSize.isEmpty() ||
           !loaded || !pending.isEmpty() || editor.selecting() || editor.decoding() || editor.is_overview())return;
        detail.source->setText("Pitch: pendiente de metadatos");
        pitchReader.emplace(editor.start_pitch());
        pitchTimer.start();
    }
    void finishPitch(){
        if(!pitchReader){pitchTimer.stop();return;}
        if(editor.selecting() || editor.decoding() || !pending.isEmpty())return;
        if(!detail.pitchResolved){
            const auto result=editor.poll_pitch(**pitchReader);
            if(result.pending)return;
            detail.pitchResolved=true;
            if(result.pitch>0.)detail.usePitch(result.pitch,text(result.origin),false);
            else detail.source->setText("Pitch: no disponible en metadatos");
        }
        pitchTimer.stop();
        pitchReader.reset();
        if(waitingForPitch){
            const bool selected=selectedWhileWaiting;
            waitingForPitch=selectedWhileWaiting=false;
            if(loaded && !edgeRoi.isEmpty() && measuredPath==current)measureEdge(selected);
        }else if(!measurement.isEmpty() && measuredPath==current && loaded){
            showMeasurement(measurement);
        }
    }
    bool edgeProgress=false,edgeDeferred=false;
    QString lastManualEdit;
    void edgeError(const QString &message){
        measurementSource.clear();
        showMeasurement({});
        detail.diagnostics->setText(message);
        detail.metrics->item(0,1)->setText(message);
    }
    void syncEdge(){
        const bool visible=(tabs->currentIndex()==1 && right->currentIndex()==2) || viewer->tool==15;
        for(auto *panel:{viewer,before}){
            panel->edgeBox=visible && measuredPath==current?QRectF(edgeRoi):QRectF();
            panel->viewport()->update();
        }
    }
    void edgeStatus(const QString &label, const QString &phase, const QString &duration, int value, int maximum=100){
        if(!pending.isEmpty()||buildingICC||batchRow>=0||exporting||inspecting>=0)return;
        edgeProgress=true;
        progress.status->setText(label);
        progress.time->setText(duration);
        progress.phase->setText(phase);
        progress.bar->setRange(0,maximum);
        progress.bar->setValue(value);
    }

    void showMeasurement(const QJsonObject &data){
        measurement=data;
        for(auto *plot:detail.plots)plot->setSeries(data);
        if(data.isEmpty()){
            detail.metrics->setRowCount(1);
            detail.metrics->setItem(0,0,new QTableWidgetItem("Estado"));
            detail.metrics->setItem(0,1,new QTableWidgetItem("Sin medición MTF"));
            detail.context->setRowCount(0);
            detail.diagnostics->setText("MTF: selecciona una ROI con un borde inclinado.");
            return;
        }
        const auto info=text(editor.measurement_tables(bytes(measurementSource),detail.pitch->value(),bytes(detail.pitchOrigin)));
        const auto tables=QJsonDocument::fromJson(info.toUtf8()).object();
        auto fill=[](QTableWidget *table,const QJsonArray &rows){
            table->setUpdatesEnabled(false);
            table->setRowCount(rows.size());
            for(int i=0;i<rows.size();++i)for(int j=0;j<2;++j){
                auto *item=new QTableWidgetItem(rows.at(i).toArray().at(j).toString());
                item->setFlags(item->flags() & ~Qt::ItemIsEditable);
                table->setItem(i,j,item);
            }
            table->setUpdatesEnabled(true);
        };
        fill(detail.metrics,tables["metrics"].toArray());
        fill(detail.context,tables["context"].toArray());
        detail.diagnostics->setText(tables["hint"].toString());
    }
    void restoreEdge(){
        const auto stored=text(editor.restore_measurement());
        if(stored.isEmpty())return;
        const auto data=QJsonDocument::fromJson(stored.toUtf8()).object();
        const auto roi=data["display_roi"].toArray();
        if(roi.size()!=4)return;
        mtfTimer.stop();
        edgeRoi=QRect(roi[0].toInt(),roi[1].toInt(),roi[2].toInt(),roi[3].toInt());
        measuredPath=current;
        measurementSource=stored;
        syncEdge();
        const auto origin=data["pitch_source"].toString();
        detail.usePitch(data["pitch"].toDouble(),origin.isEmpty()?"sidecar":origin,true);
        showMeasurement(data);
        statusBar()->showMessage("MTF recuperada del sidecar: "+QFileInfo(current).fileName());
    }
    void measureEdge(bool selected=false){
        if(!loaded||edgeRoi.isEmpty()||measuredPath!=current){
            edgeError("MTF: selecciona una ROI de borde inclinado.");
            return;
        }
        mtfTimer.stop();
        requestPitch();
        if(pitchReader){
            waitingForPitch=true;
            selectedWhileWaiting|=selected;
            return;
        }
        QElapsedTimer elapsed;
        elapsed.start();
        statusBar()->showMessage("MTF: preparando ROI a resolución real...");
        if(selected)edgeStatus("MTF: preparando ROI a resolución real",
            "ROI a resolución real: activa | MTF: pendiente | Caché: pendiente","Tiempo: --",0);
        double prepared=0.;
        try{
            const auto value=editor.auto_edge(edgeRoi.x(),edgeRoi.y(),edgeRoi.width(),edgeRoi.height());
            prepared=elapsed.nsecsElapsed()*1.e-9;
            edgeStatus("MTF: calculando curvas y métricas",
                "ROI a resolución real: lista | MTF: activo | Caché: lista","Tiempo: --",50);
            measurementSource=text(value->current_measurement());
        }catch(const std::exception &error){
            const auto message=QString::fromUtf8(error.what());
            edgeError("MTF: "+message);
            edgeStatus("MTF: análisis detenido - "+message,
                "ROI a resolución real: error | MTF: detenida | Caché: sin actualizar",
                "Total: "+ui::Progress::duration(elapsed.nsecsElapsed()*1.e-9),0);
            return;
        }
        showMeasurement(QJsonDocument::fromJson(measurementSource.toUtf8()).object());
        bool saved=false;
        try{
            saved=editor.save_measurement(bytes(measurementSource),detail.pitch->value(),bytes(detail.pitchOrigin),bytes(session.name->text()));
        }catch(const std::exception &error){
            const auto warning="Aviso: no se pudo guardar MTF en sidecar: "+QString::fromUtf8(error.what());
            logPreview(warning);
            statusBar()->showMessage(warning);
        }
        const double total=elapsed.nsecsElapsed()*1.e-9;
        const auto duration=ui::Progress::duration;
        QString info="curvas y métricas actualizadas";
        if(saved)statusBar()->showMessage("MTF guardada en sidecar: "+QFileInfo(current).fileName());
        if(selected){
            info=QString("ROI %1 + análisis %2").arg(duration(prepared),duration(total-prepared));
        }
        edgeStatus("MTF: análisis completado - "+info,
            "ROI a resolución real: lista | MTF: lista | Caché: lista","Total: "+duration(total),100);
    }
    void edgeAction(int action){
        // The filmstrip selection precedes decoding. Never export, copy or
        // change the previous photograph while its successor is loading.
        if(editor.selecting() || editor.decoding() || !pending.isEmpty()){
            if(action==4 || action==5)
                QMessageBox::information(this,"Info",action==4?"No hay medición MTF para copiar.":"No hay medición MTF para exportar.");
            else if(action==0)detail.actions.first()->setChecked(viewer->tool==15);
            return;
        }
        if(action==0){
            if(!loaded){
                detail.actions.first()->setChecked(false);
                QMessageBox::information(this,"Info","Carga primero una imagen en el visor.");
                return;
            }
            if(viewer->tool==15){
                viewer->arm(0);
                statusBar()->showMessage("Selección MTF desactivada");
            }else{
                detail.actions.first()->setChecked(false);
                tool(15);
                statusBar()->showMessage("MTF: arrastra un rectángulo alrededor de un borde inclinado");
            }
            syncEdge();
            return;
        }
        if(action==1){measureEdge();return;}
        if(action==6){
            waitingForPitch=selectedWhileWaiting=false;
            mtfTimer.stop();
            if(viewer->tool==15)viewer->arm(0);
            edgeRoi={};measuredPath.clear();measurementSource.clear();edgeDeferred=false;
            syncEdge();
            if(edgeProgress){progress.idle();edgeProgress=false;}
            showMeasurement({});
            return;
        }
        if(action==3){
            QDialog zoom(this);
            zoom.setWindowTitle("Análisis MTF");
            zoom.resize(980,720);
            auto *layout=new QVBoxLayout(&zoom);
            auto *tabs=new QTabWidget;
            for(int i=0;i<4;i++){
                auto title=detail.tabs->tabText(i);
                auto *plot=new ui::EdgePlot(title);
                plot->setMinimumHeight(560);
                plot->setSeries(measurement);
                tabs->addTab(plot,title);
            }
            layout->addWidget(tabs,1);
            auto *summary=new QLabel(detail.diagnostics->text());
            summary->setWordWrap(true);
            layout->addWidget(summary);
            auto *close=new QDialogButtonBox(QDialogButtonBox::Close);
            connect(close,&QDialogButtonBox::rejected,&zoom,&QDialog::reject);
            layout->addWidget(close);
            zoom.exec();
            return;
        }
        if((action==4 || action==5) && (measurement.isEmpty()||current!=measuredPath)){
            QMessageBox::information(this,"Info",action==4?"No hay medición MTF para copiar.":"No hay medición MTF para exportar.");
            return;
        }
        if(action==2){
            if(!loaded||edgeRoi.isEmpty()||current!=measuredPath){
                edgeError("Nitidez automática: selecciona primero una ROI MTF.");
                return;
            }
            QElapsedTimer started;
            started.start();
            statusBar()->showMessage("Nitidez automática: evaluando ROI a resolución real...");
            auto *sharp=right->findChild<QSlider*>("slider_sharpen");
            auto *radius=right->findChild<QSlider*>("slider_radius");
            require(sharp&&radius,"No se encuentra el control de nitidez");
            mtfTimer.stop();
            auto search=editor.auto_edge(edgeRoi.x(),edgeRoi.y(),edgeRoi.width(),edgeRoi.height());
            auto source=current;
            const int total=int(search->count());
            for(int i=0;i<total;++i){
                const auto label=QString("Nitidez automática: evaluando combinaciones - combinación %1/%2 (cantidad=%3, radio=%4)")
                    .arg(i+1).arg(total).arg(search->next_amount()/100.,0,'f',2).arg(search->next_radius()/10.,0,'f',1);
                edgeStatus(label,"ROI a resolución real: lista | MTF: activo | Caché: lista",
                    QString("Paso %1/%2 | transcurrido %3").arg(i+1).arg(total)
                        .arg(ui::Progress::duration(started.nsecsElapsed()*1.e-9)),i+1,total);
                if(i%6==0)QApplication::processEvents(QEventLoop::ExcludeUserInputEvents);
                if(source!=current||!loaded||editor.decoding())return;
                search->step();
            }
            if(!search->evaluated()){
                edgeStatus("MTF: análisis detenido - Sin combinación válida.",
                    "ROI a resolución real: error | MTF: detenida | Caché: sin actualizar",
                    "Total: "+ui::Progress::duration(started.nsecsElapsed()*1.e-9),0);
                edgeError("Nitidez automática: no se encontró una combinación válida.");
                return;
            }
            const auto optimum=QJsonDocument::fromJson(text(search->optimal()).toUtf8()).object();
            const auto manualTime=progress.last->text();
            sharp->setValue(optimum["amount_slider"].toInt());
            radius->setValue(optimum["radius_slider"].toInt());
            if(rendering)lastManualEdit=manualTime;
            measureEdge();
            if(measurement.isEmpty())return;
            edgeStatus(QString("Nitidez automática completada - %1/%2 combinaciones evaluadas")
                    .arg(int(search->evaluated())).arg(total),
                "ROI a resolución real: lista | MTF: lista | Caché: lista",
                "Total: "+ui::Progress::duration(started.nsecsElapsed()*1.e-9),100);
            auto number=[this](QString key){
                auto v=measurement["metrics"].toObject()[key];
                return v.isDouble()?QString::number(v.toDouble(),'f',6)+" c/p":QString("no cruza");
            };
            statusBar()->showMessage(QString("Nitidez automática aplicada: cantidad=%1, radio=%2, MTF50=%3, MTF50P=%4, halo=%5%")
                .arg(sharp->value()/100.,0,'f',2).arg(radius->value()/10.,0,'f',1)
                .arg(number("mtf50"),number("mtf50p")).arg(optimum["halo"].toDouble()*100.,0,'f',1));
        }
        if(action==4){
            QApplication::clipboard()->setText(text(editor.format_measurement(bytes(measurementSource),detail.pitch->value(),bytes(detail.pitchOrigin),false)));
            statusBar()->showMessage("Datos MTF copiados al portapapeles");
        }
        if(action==5){
            auto folder=QDir(activeDirs["work"].toString(QDir::currentPath()));
            auto path=folder.filePath(QFileInfo(current).completeBaseName()+"_mtf.csv");
            const auto title=tr("Exportar MTF CSV");
            const auto source=current;
            const auto report=measurementSource;
            const auto file=QFileDialog::getSaveFileName(this,title,path,"CSV (*.csv);;Todos (*)",
                                                         nullptr,QFileDialog::DontConfirmOverwrite);
            if(file.isEmpty() || source!=current || report!=measurementSource)return;
            try{
                const auto target=editor.mtf_target(bytes(QDir::toNativeSeparators(file)));
                const auto out=text(target->output_path());
                if(!confirmOutput(*target,title,out) || source!=current || report!=measurementSource)return;
                editor.save_mtf_csv(*target,bytes(report),detail.pitch->value(),bytes(detail.pitchOrigin));
                statusBar()->showMessage("Datos MTF exportados: "+out);
            }catch(const std::exception &e){
                QMessageBox::critical(this,tr("Error"),QString::fromUtf8(e.what()));
            }
        }
    }
    void setupEdge(){
        pitchTimer.setInterval(35);
        connect(&pitchTimer,&QTimer::timeout,this,[this]{attempt([this]{finishPitch();});});
        for(int i=0;i<detail.actions.size();i++)bind(detail.actions[i],[this,i]{edgeAction(i);});
        detail.actions[0]->setCheckable(true);
        auto visible=[this]{
            const bool showing=tabs->currentIndex()==1 && right->currentIndex()==2;
            if(!showing && viewer->tool==15)viewer->arm(0);
            if(!showing && mtfTimer.isActive()){mtfTimer.stop();edgeDeferred=true;}
            if(showing && !updating && !initialFrame && !editor.decoding() && editor.is_overview()){
                attempt([this]{refineSource();});
            }
            if(showing)requestPitch();
            if(showing && edgeDeferred && !editor.decoding()){edgeDeferred=false;mtfTimer.start();}
            syncEdge();
        };
        connect(right,&QTabWidget::currentChanged,this,visible);
        connect(tabs,&QTabWidget::currentChanged,this,visible);
        showMeasurement({});
        mtfTimer.setSingleShot(true);
        mtfTimer.setInterval(250);
        connect(&mtfTimer,&QTimer::timeout,this,[this]{
            if(detail.recalc->isChecked()&&measuredPath==current&&!edgeRoi.isEmpty()&&loaded&&!editor.decoding())
                attempt([this]{measureEdge();});
        });
        for(auto *input:{detail.pitch,detail.mmX,detail.mmY})connect(input,&QDoubleSpinBox::valueChanged,this,[this]{
            if(!measurement.isEmpty())attempt([this]{showMeasurement(measurement);});
        });
    }

    QJsonObject chartSeries(const QJsonObject &report,const QString &label) const {
        const auto field=label=="CA lateral"?QString("chromatic_aberration"):label.toLower();
        auto samples=report["curves"].toObject()[field].toArray();
        const auto keys=label=="CA lateral"?QStringList{"red","green","blue"}:
            QStringList{label=="ESF"?"signal":label=="LSF"?"derivative":"modulation"};
        QJsonArray x;
        QJsonObject result;
        for(auto point:samples)x.append(point.toObject()[label=="MTF"?"frequency_cycles_per_pixel":"distance_px"]);
        result[label=="MTF"?"frequency":"distance"]=x;
        for(const auto &key:keys){
            QJsonArray series;
            for(auto point:samples)series.append(point.toObject()[key]);
            result[keys.size()==1?field:key]=series;
        }
        return result;
    }

    void compareMtf(const QStringList &paths){
        require(paths.size()==2,"Selecciona exactamente dos miniaturas con datos MTF guardados.");
        QStringList names,missing;
        QList<QJsonObject> reports;
        for(auto &path:paths){
            auto report=QJsonDocument::fromJson(text(editor.saved_measurement(bytes(path))).toUtf8()).object();
            names<<QFileInfo(path).fileName();
            if(!report["summary"].isObject())missing<<names.last();
            reports<<report;
        }
        if(!missing.isEmpty()){
            QMessageBox::information(this,"Comparar MTF","No hay MTF guardada para: "+missing.join(", "));
            return;
        }
        QDialog dialog(this);
        dialog.setWindowTitle("Comparación MTF");
        dialog.resize(860,560);
        auto *layout=new QVBoxLayout(&dialog);
        auto *pages=new QTabWidget;
        auto *table=new QTableWidget(0,4);
        table->setHorizontalHeaderLabels({"Dato",names[0],names[1],"Diferencia segunda - primera"});
        table->setEditTriggers(QAbstractItemView::NoEditTriggers);
        table->setSelectionBehavior(QAbstractItemView::SelectRows);
        table->setAlternatingRowColors(true);
        table->verticalHeader()->hide();
        for(int i=0;i<4;i++)table->horizontalHeader()->setSectionResizeMode(i,i==0||i==3?QHeaderView::ResizeToContents:QHeaderView::Stretch);
        auto row=[table](const QStringList &cells){
            int index=table->rowCount();table->insertRow(index);
            for(int j=0;j<cells.size();j++)table->setItem(index,j,new QTableWidgetItem(cells[j]));
        };
        auto a=reports[0]["summary"].toObject(),b=reports[1]["summary"].toObject();
        auto roi=[](const QJsonObject &s){
            auto r=s["roi"].toArray();
            return r.size()==4?QString("x=%1, y=%2, w=%3, h=%4 px").arg(r[0].toInt()).arg(r[1].toInt()).arg(r[2].toInt()).arg(r[3].toInt()):QString("sin dato");
        };
        row({"Archivo",names[0],names[1],{}});
        row({"Medición",a["measured_at"].toString("sin dato"),b["measured_at"].toString("sin dato"),{}});
        row({"ROI",roi(a),roi(b),{}});
        auto metric=[&](QString label,QString field,int precision=6,QString unit={},double factor=1.){
            auto number=[&](QJsonValue v){
                for(auto key:field.split('.'))v=v.toObject()[key];
                return v;
            };
            auto format=[&](QJsonValue v){return v.isDouble()?QString::number(v.toDouble()*factor,'f',precision)+unit:QString("sin dato");};
            auto first=number(a),second=number(b);
            QString delta;
            if(first.isDouble()&&second.isDouble()){
                auto d=second.toDouble()-first.toDouble();
                delta=(std::signbit(d)?"":"+")+format(d);
            }
            if(!unit.isEmpty())label+=" ("+unit.trimmed()+")";
            row({label,format(first),format(second),delta});
        };
        for(auto key:QStringList{"mtf50","mtf50p","mtf30","mtf10"}){
            metric(key.toUpper(),key,6," c/p");
            metric(key.toUpper(),key+"_lp_per_mm",2," lp/mm");
        }
        metric("Nyquist","nyquist_lp_per_mm",2," lp/mm");
        metric("Acutancia","acutance");
        metric("Ángulo de borde","edge_angle_degrees",3,"°");
        metric("Contraste de borde","edge_contrast");
        metric("Sobreimpulso","overshoot",3,"%",100.);
        metric("Subimpulso","undershoot",3,"%",100.);
        metric("CA area","chromatic_aberration.area_pixels",4," px");
        metric("CA cruce max","chromatic_aberration.crossing_pixels",4," px");
        metric("CA R-G","chromatic_aberration.red_green_shift_pixels",4," px");
        metric("CA B-G","chromatic_aberration.blue_green_shift_pixels",4," px");
        metric("Post-Nyquist pico","post_nyquist.peak_frequency",6," c/p");
        metric("Post-Nyquist pico","post_nyquist.peak_modulation");
        metric("Energía post/Nyquist","post_nyquist.energy_ratio");
        pages->addTab(table,"Métricas MTF");
        for(auto name:QStringList{"ESF","LSF","MTF","CA lateral"}){
            auto *plot=new ui::ComparisonPlot(name);
            plot->setSizePolicy(QSizePolicy::Expanding,QSizePolicy::Expanding);
            plot->compare(chartSeries(reports[0],name),chartSeries(reports[1],name),names);
            pages->addTab(plot,name);
        }
        layout->addWidget(pages,1);
        auto *close=new QDialogButtonBox(QDialogButtonBox::Close);
        connect(close,&QDialogButtonBox::rejected,&dialog,&QDialog::reject);
        layout->addWidget(close);
        dialog.exec();
    }
