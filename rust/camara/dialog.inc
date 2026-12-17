        auto camera=[&](QString label){
            if(!root.exists(".qa-camara"))return;
            right->setCurrentIndex(0);
            auto shot=[&](QString name){
                snapshot(name);
                QFile elapsed(dir.filePath("rust-"+name+"-elapsed.txt"));
                require(elapsed.open(QIODevice::NewOnly|QIODevice::WriteOnly),"Faltan tiempos del visor");
                elapsed.write(progress.last->text().toUtf8());
                elapsed.close();
                auto state=states[name].toObject();
                QJsonArray options;
                for(int i=0;i<iccFiles->count();++i)options.append(iccFiles->itemText(i));
                state["options"]=options;
                state["selected"]=iccFiles->currentText();
                state["statusICC"]=iccStatus->text();
                state["availability"]=iccAvailability->text();
                state["selectedFile"]=iccFile->text();
                state["sessionICC"]=iccInfo->text();
                state["existing"]=existing->isChecked();
                state["standard"]=standard->isChecked();
                state["combo"]=iccFiles->isEnabled();
                state["generic"]=space->currentText();
                state["active"]=tabs->currentIndex();
                state["report"]=exportLog->toPlainText();
                states[name]=state;
                for(auto file:{QString("00_configuraciones/session.json"), QString("01_ORG/01_Muestra.dng.probraw.json")}){
                    require(QFile::copy(root.filePath(file),dir.filePath("rust-"+name+"-"+QFileInfo(file).fileName())),"No se pudo conservar el documento");
                }
                require(viewer->result().save(dir.filePath("rust-"+name+"-screen.png"),"PNG"),"Falta la imagen de monitor");
                require(colorimetric.save(dir.filePath("rust-"+name+"-srgb.png"),"PNG"),"Falta el histograma");
            };
            shot(label);
            if(label=="calibracion" && root.exists(".qa-activar")){
                require(iccFiles->count()==2,"Catálogo inesperado");
                existing->click();
                iccFiles->setCurrentIndex(1);
                iccFiles->activated(1);
                ready();
                for(int i=0;i<14;++i)settle();
                shot("activada");
            }
            if(label=="calibracion" && root.exists(".qa-generico")){
                require(existing->isChecked(),"Falta ICC de entrada");
                standard->click();
                ready();
                for(int i=0;i<14;++i)settle();
                shot("estandar");
            }
            right->setCurrentIndex(3);
        };
