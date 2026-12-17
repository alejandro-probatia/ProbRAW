            auto write=[&](QString label,QJsonDocument doc){
                QFile f(dir.filePath(label+".json"));require(f.open(QIODevice::WriteOnly),"Registro");
                f.write(doc.toJson());
            };
            {
                ui::Progress panel;
                QStatusBar bottom;
                std::unique_ptr<QWidget> holder(panel.build(&bottom));
                QJsonArray rows;
                auto recordPhase=[&]{
                    rows.append(QJsonArray{panel.status->text(),panel.time->text(),panel.phase->text(),
                        panel.bar->minimum(),panel.bar->maximum(),panel.bar->value()});
                };
                panel.startLoad("Corta.tiff",.6);
                panel.updateLoad("Corta.tiff",.8);
                require(!panel.loadVisible,"Se anunció una carga rápida");
                panel.updateLoad("Corta.tiff",1.01);
                require(panel.loadVisible,"Faltó el umbral de un segundo");
                for(bool success:{true,false}){
                    panel.startLoad("Carta.tiff",2.);
                    for(double now:{0.,.5,1.5,3.2}){
                        panel.updateLoad("Carta.tiff",now);
                        recordPhase();
                    }
                    panel.finishLoad("Carta.tiff",success,3.2);
                    require(panel.showingResult(),"Faltó el estado tras la carga");
                    recordPhase();
                }
                write("native_progress",QJsonDocument(rows));
            }
            auto dump=[&](QString label){
                QJsonArray rows;
                for(auto *w:findChildren<QWidget*>()){
                    if(!w->isVisible())continue;
                    QString v;
                    if(auto *b=qobject_cast<QAbstractButton*>(w))v=b->text();
                    else if(auto *b=qobject_cast<QComboBox*>(w))v=b->currentText();
                    else if(auto *b=qobject_cast<QLabel*>(w))v=b->text();
                    else if(auto *b=qobject_cast<QLineEdit*>(w))v=b->text();
                    const auto pt=w->mapTo(this,QPoint());
                    rows.append(QJsonArray{pt.x(),pt.y(),w->width(),w->height(),w->metaObject()->className(),v.left(160),w->isEnabled()});
                }
                write(label,QJsonDocument(rows));
            };
            auto finish=[this]{
                if(!pending.isEmpty())finishImage(true);
                while(rendering)paintFrame(true);
                if(sampling)finishSamples(true);
            };
            auto capture=[&](QString key){
                QJsonObject result;
                for(auto *t:{sampleTable,groupTable}){
                    QJsonArray table;
                    for(int i=0;i<t->rowCount();++i){
                        QJsonArray row;
                        for(int j=0;j<t->columnCount();++j)row.append(t->item(i,j)->text());
                        table.append(row);
                    }
                    result[t==sampleTable?"table":"summary"]=table;
                }
                result["data"]=sampleModel["data"];
                result["message"]=sampleLabel->text();
                write("native_"+key,QJsonDocument(result));
            };
            compare->click();finish();settle();
            require(before->isVisible() && viewer->isVisible(),"Comparación A/B");
            snapshot("samples_ab");
            compare->click();finish();
            right->setCurrentIndex(1);settle();
            auto *graph=colors.tonePanel.graph;
            auto *parent=graph->parentWidget();
            while(parent && !qobject_cast<QScrollArea*>(parent))parent=parent->parentWidget();
            auto *area=qobject_cast<QScrollArea*>(parent);
            require(area && area->widget(),"Falta el panel de tono");
            area->verticalScrollBar()->setValue(graph->mapTo(area->widget(),QPoint()).y()-30);
            require(!graph->visibleRegion().isEmpty(),"La curva no está a la vista");
            snapshot("samples_curve");
            area->verticalScrollBar()->setValue(0);
            right->setCurrentIndex(0);settle();
            dump("qt_a");
            pickerIcon->click();settle();
            require(viewer->tool==9&&picker->isChecked()&&analysisTabs->currentIndex()==3,"Activación cuentagotas");
            dump("qt_b");snapshot("samples_empty");
            write("native_picker",QJsonDocument(QJsonObject{{"status",statusBar()->currentMessage()}}));
            auto measure=[&](int size,int x,int y){
                matrix->setCurrentIndex(size);viewer->selected(9,{double(x),double(y)},{double(x),double(y)});
                require(sampling,"No arrancó la lectura");
                finish();
            };
            measure(2,31,31);measure(4,0,0);
            editSample("new",-1,"Grises y color");
            measure(1,231,150);measure(0,719,479);measure(3,90,60);
            require(sampleTable->rowCount()==5&&groupTable->rowCount()==2,"Tabla incompleta");
            capture("five");
            sampleTable->item(1,2)->setText("Esquina");
            sampleTable->item(1,3)->setText("Texto áé ñ");
            sampleTable->item(4,1)->setText("Conjunto 1");
            groupRef->setCurrentIndex(1);
            editSample("marker",1,"#eab308");
            sampleTable->selectRow(1);
            capture("edited");
            snapshot("samples_table");
            sampleView->setCurrentIndex(1);snapshot("samples_cards");
            require(cards->count()>=5 && sampleStack->currentIndex()==1 && viewer->selectedMarker==1,"Fichas o marcadores");
            sampleView->setCurrentIndex(0);
            auto refreshActions=sampleTable->actions();
            auto refresh=std::find_if(refreshActions.begin(),refreshActions.end(),[](QAction *a){
                return a->shortcut()==QKeySequence(QKeySequence::Refresh);
            });
            require(refresh!=refreshActions.end(),"Falta la actualización de la tabla");
            (*refresh)->trigger();
            capture("refreshed");
            picker->click();require(!pickerIcon->isChecked()&&viewer->tool==0,"Salir");
            editSample("delete",1);
            require(sampleTable->rowCount()==4,"Borrar");
            history(false);finish();
            require(sampleTable->rowCount()==5,"Deshacer");
            history(true);finish();
            require(sampleTable->rowCount()==4,"Rehacer");
            history(false);finish();
            editor.flush_photo();
            capture("undo");
            measure(2,32,32);
            auto checkedRow=sampleModel["data"].toObject()["samples"].toArray().at(1).toObject();
            require(checkedRow["marker_color"]=="#eab308","La toma nueva cambió el marcador editado");
            history(false);finish();
            editor.flush_photo();
            openImage(dir.filePath("Otra.tiff"));finish();
            require(sampleTable->rowCount()==0&&viewer->markers.isEmpty(),"Otra fotografía heredó las muestras");
            openImage(image);finish();
            require(sampleTable->rowCount()==5,"Recuperar mochila");
            capture("reopen");
            auto original=sampleTable->item(0,7)->text();
            exposure->setValue(-1.);finish();readSamples(false);finish();
            require(sampleTable->item(0,7)->text()!=original,"La exposición no actualizó Lab");
            editSample("clear");
            require(sampleTable->rowCount()==0&&groupTable->rowCount()==1,"Limpiar tomas");
            history(false);finish();
            require(sampleTable->rowCount()==5,"Deshacer limpieza");
            editor.flush_photo();
            auto *generationMode=findChild<QRadioButton*>("chartMode");
            require(generationMode,"Modo de carta ausente");
            auto testRoot=dir.filePath("session");
            showSession(text(editor.activate_session(bytes(testRoot),true)),true);
            generationMode->click();
            auto referenceDialog=[&](bool create){
                auto *open=findChild<QPushButton*>(create?"newReference":"editReference");
                require(open&&open->isEnabled(),"No se puede editar la referencia");
                QTimer guard,act;
                guard.setInterval(3500);
                connect(&guard,&QTimer::timeout,this,[]{
                    if(auto *dialog=qobject_cast<QDialog*>(QApplication::activeModalWidget()))dialog->reject();
                });
                guard.start();
                bool done=false;
                QJsonArray swatches;
                act.setSingleShot(true);
                connect(&act,&QTimer::timeout,this,[&]{
                    auto *d=qobject_cast<QDialog*>(QApplication::activeModalWidget());
                    if(!d)return;
                    auto *t=d->findChild<QTableWidget*>("referenceTable");
                    auto *controls=d->findChild<QDialogButtonBox*>();
                    if(!controls||!t||t->rowCount()!=24)return;
                    for(int i=0;i<24;i++)swatches.append(t->item(i,0)->background().color().name());
                    for(auto *b:d->findChildren<QPushButton*>())if(b->text()=="Añadir parche")b->click();
                    if(t->rowCount()!=25)return;
                    t->selectRow(24);
                    for(auto *b:d->findChildren<QPushButton*>())if(b->text()=="Eliminar selección")b->click();
                    if(t->rowCount()!=24)return;
                    if(create){
                        t->item(0,3)->setText("46,1250");
                        t->item(0,2)->setText("Piel en sombra");
                    }else{
                        if(t->item(0,2)->text()!="Piel en sombra"||t->item(0,3)->text()!="46.1250")return;
                        t->item(1,2)->setText("Piel iluminada");
                    }
                    if(!d->grab().save(dir.filePath(create?"new.png":"edit.png")))return;
                    controls->button(QDialogButtonBox::Save)->click();
                    done=d->result()==QDialog::Accepted;
                });
                act.start(100);open->click();guard.stop();
                require(done,"No se guardó la referencia");
                if(create)write("swatches",QJsonDocument(swatches));
                return referencePath->text();
            };
            auto created=referenceDialog(true);
            require(referenceDialog(false)==created,"Versión incorrecta");
            require(QFileInfo::exists(created)&&referenceList->count()>=2,"Referencia no listada");
            showSession(text(editor.activate_session(bytes(testRoot),false)),true);
            require(referencePath->text()==created,"No se restauró la referencia de la sesión");
            QFile copied(created);
            require(copied.copy(dir.filePath("catalogue.json")),"Catálogo no disponible");
            auto rawPath=dir.filePath("camera.dng");
            openImage(rawPath);finish();
            require(colorimetric.size()==QSize(720,480),"Tamaño del sensor");
            require(decode.four->isEnabled()&&!decode.edge->isReadOnly()&&!decode.suppress->isReadOnly()
                    &&!decode.blackValue->isReadOnly(),"Controles de revelado inactivos");
            decode.four->click();finish();
            decode.suppress->setValue(2);finish();
            decode.blackValue->setValue(350);
            decode.black->setCurrentIndex(decode.black->findData("fixed"));finish();
            const auto full=colorimetric;
            decode.edge->setValue(7);finish();
            require(colorimetric.size()==QSize(706,466),"Recorte de sensor");
            auto cropped=colorimetric;
            history(false);finish();
            require(decode.edge->value()==0&&colorimetric==full,"Deshacer borde");
            history(true);finish();
            require(decode.edge->value()==7&&colorimetric==cropped,"Rehacer borde");
            auto verifyDecode=[&]{
                require(decode.four->isChecked()&&decode.suppress->value()==2&&decode.edge->value()==7
                        &&decode.black->currentData()=="fixed"&&decode.blackValue->value()==350,
                        "Persistencia de los controles de revelado");
            };
            verifyDecode();
            editor.flush_photo();
            openImage(image);finish();
            openImage(rawPath);finish();
            verifyDecode();
            require(colorimetric==cropped,"Persistencia del revelado");
            auto waitChart=[&]{
                QElapsedTimer clock;clock.start();
                while(buildingICC&&clock.elapsed()<65000){
                    QEventLoop loop;QTimer::singleShot(30,&loop,&QEventLoop::quit);loop.exec();
                }
                require(!buildingICC,"Tiempo de perfilado agotado");
                qInfo()<<statusBar()->currentMessage();
                finish();
            };
            auto mark=[&]{
                auto *gridAction=static_cast<QAction*>(nullptr);
                for(auto *a:findChildren<QAction*>())if(a->text()=="Mostrar rejilla en el visor")gridAction=a;
                require(gridAction && gridAction->isEnabled(),"Falta la acción de la rejilla en Perfil ICC");
                gridAction->trigger();
                require(viewer->corners.size()==4&&pointsLabel->text()=="Puntos: 4/4","Marcado incompleto");
            };
            showSession(text(editor.activate_session(bytes(testRoot),false)),true);
            profileType->setCurrentIndex(1);
            profileConfidence->setValue(.40);
            profileFallback->setChecked(true);
            profileQuality->setCurrentIndex(0);
            profileModel->setCurrentIndex(1);
            profileExtra->setText("-D \"Prueba de museo\" -u -R");
            saveSession();
            showSession(text(editor.activate_session(bytes(testRoot),false)),true);
            require(profileType->currentIndex()==1&&profileFallback->isChecked()&&profileConfidence->value()==.4
                    &&profileQuality->currentIndex()==0&&profileModel->currentIndex()==1
                    &&profileExtra->text().contains("Prueba de museo"),"La sesión ha perdido ajustes de ArgyllCMS");
            auto profileInput=dir.filePath("profile.dng");
            openImage(profileInput);finish();
            generationMode->click();
            profileType->setCurrentIndex(0);
            profileFallback->setChecked(false);
            profileModel->setCurrentIndex(0);
            profileFormat->setCurrentIndex(1);
            auto manual=dir.filePath("chart.json");
            mark();
            write("manual_recipe",QJsonDocument::fromJson(text(editor.recipe_json()).toUtf8()));
            saveDetection(manual);
            waitChart();
            require(QFileInfo::exists(manual)&&QFileInfo::exists(dir.filePath("chart.developed.tiff"))
                    &&QFileInfo::exists(dir.filePath("chart.overlay.png")),"No se guardó la detección manual");
            auto target=dir.filePath("test.icm");
            auto *iccOut=findChild<QLineEdit*>("profileOutput");
            iccOut->setText(dir.filePath("test.icc"));
            auto *go=findChild<QPushButton*>("buildICC");
            require(go&&go->isEnabled(),"No se pudo iniciar el perfilado");
            go->click();require(buildingICC,"No se envió el perfilado");waitChart();
            require(QFileInfo::exists(target)&&!profileOutput->toPlainText().isEmpty(),"Falta el perfil ICM");
            write("actions",QJsonDocument(QJsonObject{{"checks",true},{"decode",true},{"profile",true}}));
            return;
