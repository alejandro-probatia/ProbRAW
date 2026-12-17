    void savePreviewSettings(){
        windowSettings.setValue("preview/fast_raw_preview",false);
        windowSettings.setValue("preview/max_side",0);
        windowSettings.setValue("preview/precision_detail_1to1",detail.precision->isChecked());
        windowSettings.remove("preview/png_path");
        syncSettings(windowSettings);
    }

    QDialog *preferencesDialog=nullptr;
    void globalOptions(){
        if(preferencesDialog){
            preferencesDialog->show();
            preferencesDialog->raise();
            preferencesDialog->activateWindow();
            return;
        }
        const auto data=desktopPreferences();
        auto *dlg=new QDialog(this);
        preferencesDialog=dlg;
        dlg->setWindowTitle("Configuracion global de ProbRAW");
        dlg->resize(760,620);
        auto *layout=new QVBoxLayout(dlg);
        layout->addWidget(ui::note("Ajustes globales de trazabilidad, C2PA, previsualizacion y gestion de color del monitor. Estos controles no modifican la imagen por si mismos; definen infraestructura de firma y visualizacion.","color: #d4d4d4;"));
        auto *options=new QTabWidget;
        layout->addWidget(options,1);
        auto page=[options](QString title){
            auto *widget=new QWidget;
            auto *area=new QScrollArea;
            area->setWidgetResizable(true);
            area->setWidget(widget);
            options->addTab(area,title);
            return widget;
        };
        auto *general=new QVBoxLayout(page("General"));
        auto *languageBox=new QGroupBox("Idioma");
        auto *languageGrid=new QGridLayout(languageBox);
        auto *language=new QComboBox;
        language->setObjectName("interfaceLanguage");
        language->addItem("Español","es");
        language->setEnabled(false);
        languageGrid->addWidget(new QLabel("Idioma de la interfaz"),0,0);
        languageGrid->addWidget(language,0,1);
        languageGrid->addWidget(ui::info("Idioma","La interfaz se mantiene en español para evitar mezclar traducciones parciales."),1,0,1,2);
        general->addWidget(languageBox);
        general->addStretch(1);
        auto *signatureLayout=new QVBoxLayout(page("Firma / C2PA"));
        auto group=[signatureLayout](QString title){
            auto *box=new QGroupBox(title);
            signatureLayout->addWidget(box);
            return new QGridLayout(box);
        };
        auto pathField=[this,dlg,&data](QGridLayout *grid,int row,QString key,QString label){
            auto *line=new QLineEdit(data[key].toString());
            line->setObjectName(key);
            line->setPlaceholderText("Selecciona un archivo");
            line->setStatusTip(label);
            auto *pick=ui::pathRow(grid,row,label,line);
            grid->itemAtPosition(row,0)->widget()->setToolTip(label);
            pick->setAccessibleName("Seleccionar archivo");
            pick->setToolTip("Seleccionar archivo");
            pick->setStatusTip(pick->toolTip());
            pick->setMinimumWidth(36);
            connect(pick,&QPushButton::clicked,dlg,[this,line]{
                auto start=line->text().trimmed();
                auto f=QFileDialog::getOpenFileName(this,"Selecciona archivo",start.isEmpty()?folder->toolTip():start);
                if(!f.isEmpty()){line->setText(f);emit line->editingFinished();}
            });
            return line;
        };
        auto add=[&](QGridLayout *grid,int row,QString title,QWidget *field){
            grid->addWidget(new QLabel(title),row,0);
            grid->addWidget(field,row,1,1,2);
        };
        auto password=[](QString id){
            auto *line=new QLineEdit;
            line->setObjectName(id);
            line->setEchoMode(QLineEdit::Password);
            line->setPlaceholderText("No se guarda");
            return line;
        };
        auto *proof=group("ProbRAW Proof");
        auto *priv=pathField(proof,0,"PROOF_KEY","Clave privada Proof (Ed25519)");
        auto *pub=pathField(proof,1,"PROOF_PUBLIC_KEY","Clave publica Proof");
        auto *pass=password("proofPassword");
        auto *name=new QLineEdit(data["PROOF_SIGNER_NAME"].toString("ProbRAW local signer"));
        name->setObjectName("PROOF_SIGNER_NAME");
        add(proof,2,"Frase clave Proof",pass);
        add(proof,3,"Firmante Proof",name);
        auto *gen=ui::push("Generar identidad local Proof");
        proof->addWidget(gen,4,0,1,3);
        auto note=[](const QString &text){return ui::note(text,"color: #d4d4d4; padding-top: 4px;");};
        proof->addWidget(note("Firma autonoma obligatoria para los TIFF finales. Vincula RAW, TIFF, receta, perfil y ajustes sin depender de una autoridad central."),5,0,1,3);
        auto *c2pa=group("C2PA / CAI");
        auto *cert=pathField(c2pa,0,"C2PA_CERT","Certificado C2PA opcional (PEM)");
        auto *key=pathField(c2pa,1,"C2PA_KEY","Clave privada C2PA opcional");
        auto *secret=password("certificatePassword");
        add(c2pa,2,"Frase clave C2PA",secret);
        auto *algorithm=new QComboBox;
        algorithm->setObjectName("C2PA_ALG");
        algorithm->addItems({"ps256","ps384","es256","es384"});
        algorithm->setCurrentText(data["C2PA_ALG"].toString("ps256"));
        add(c2pa,3,"Algoritmo C2PA",algorithm);
        auto url=data["C2PA_TIMESTAMP_URL"].toString();
        auto *tsa=new QLineEdit(url.isEmpty()?QStringLiteral("http://timestamp.digicert.com"):url);
        tsa->setObjectName("C2PA_TIMESTAMP_URL");
        add(c2pa,4,"Servidor TSA",tsa);
        auto *agent=new QLineEdit(data["C2PA_SIGNER_NAME"].toString("ProbRAW"));
        agent->setObjectName("C2PA_SIGNER_NAME");
        add(c2pa,5,"Firmante C2PA",agent);
        c2pa->addWidget(note("C2PA se usa automaticamente con una identidad local de laboratorio cuando no hay certificado externo. Los certificados CAI oficiales solo son necesarios si se quiere aparecer como firmante reconocido por su lista de confianza."),6,0,1,3);
        signatureLayout->addStretch(1);
        auto *display=new QGridLayout(page("Vista previa / monitor"));
        auto *automatic=new QCheckBox("Gestion de color del monitor (SO/Qt)");
        auto *manual=new QCheckBox("Perfil manual: usar un ICC especifico");
        automatic->setObjectName("systemMonitor");
        manual->setObjectName("manualMonitor");
        automatic->setToolTip("Usa el perfil ICC del monitor desde el SO/Qt cuando esta disponible y convierte la vista previa con LittleCMS. Los pixeles ya convertidos se entregan como RGB de dispositivo para evitar una segunda conversion del compositor. El TIFF no usa este perfil. Desactiva el perfil manual cuando se elige este modo.");
        manual->setToolTip("Activa para usar este ICC como destino de monitor en LittleCMS. Util para prueba en pantalla o cuando el SO no reporta el perfil correcto.");
        automatic->setChecked(data["auto"].toBool(true));
        manual->setChecked(!automatic->isChecked());
        auto policy=[](const QString &s){return ui::note(s,"color: #a6a6a6;");};
        display->addWidget(ui::note("Opciones globales de navegacion y visualizacion. La vista RAW se mantiene siempre a 100% de pixeles reales para conservar la referencia colorimetrica y de nitidez.","color: #d4d4d4; padding-bottom: 6px;"),0,0,1,3);
        display->addWidget(policy("Politica fija: vista previa RAW exacta 1:1, sin saltos automaticos de resolucion."),1,0,1,3);
        // Keep the legacy hidden control in its grid cell, as in the original UI.
        auto *fastPreview=new QCheckBox("Modo de vista previa RAW rapido");
        fastPreview->setEnabled(false);
        fastPreview->hide();
        display->addWidget(fastPreview,1,0,1,3);
        display->addWidget(new QLabel("Resolucion de vista previa"),2,0);
        display->addWidget(policy("Fija: siempre usa la fuente completa a 100% de pixeles reales."),2,1,1,2);
        display->addWidget(automatic,3,0,1,3);
        display->addWidget(manual,4,0,1,3);
        auto *monitor=pathField(display,5,"monitor","Perfil ICC monitor");
        auto *detect=ui::push("Detectar");
        auto *status=ui::note("","color: #d4d4d4;");
        auto *displayRow=new QHBoxLayout;
        displayRow->addWidget(detect);
        displayRow->addWidget(status,1);
        display->addLayout(displayRow,6,0,1,3);
        display->addWidget(policy("Exportacion PNG: se elige destino con 'Guardar vista previa PNG' (Guardar como...)."),7,0,1,3);
        auto *purge=ui::push("Limpiar caché");
        auto *cacheRow=new QHBoxLayout;
        cacheRow->addWidget(purge);
        cacheRow->addStretch(1);
        display->addLayout(cacheRow,8,0,1,3);
        display->setRowStretch(9,1);
        connect(purge,&QPushButton::clicked,dlg,[this]{attempt([&]{
            if(QMessageBox::question(this,"Limpiar caché","Se eliminaran cachés de vistas previas y miniaturas (sesion y usuario).\nSe regeneraran cuando sea necesario.\n\n¿Continuar?",
                    QMessageBox::Yes|QMessageBox::No,QMessageBox::Yes)!=QMessageBox::Yes)return;
            thumbnails.clear();
            thumbnails.waitForDone();
            const auto count=editor.clear_view_caches();
            if(!folder->toolTip().isEmpty())setDirectory(folder->toolTip(),true);
            if(loaded)refresh();
            statusBar()->showMessage(QString("Caché limpiada: %1 carpetas, %2 archivos.").arg(qulonglong(count.directories)).arg(qulonglong(count.files)));
            QStringList errors;
            for(const auto &error:count.errors)errors.append(text(error));
            if(!errors.isEmpty())QMessageBox::warning(this,"Caché parcialmente limpiada",errors.mid(0,6).join("\n"));
        });});
        auto *buttons=new QHBoxLayout;
        buttons->addStretch(1);
        auto *apply=ui::push("Guardar configuracion");
        apply->setObjectName("savePreferences");
        auto *close=ui::push("Cerrar");
        close->setObjectName("hidePreferences");
        buttons->addWidget(apply);
        buttons->addWidget(close);
        layout->addLayout(buttons);
        auto activate=[=]{
            const auto json=QJsonDocument(desktopPreferences()).toJson(QJsonDocument::Compact);
            configure(json.toStdString(),bytes(pass->text()),bytes(secret->text()));
        };
        auto saveSignature=[=,this]{
            auto &ini=windowSettings;
            for(auto *field:{priv,pub,name,cert,key,agent,tsa}){
                auto value=field->text().trimmed();
                if(field==name && value.isEmpty())value="ProbRAW local signer";
                if(field==agent && value.isEmpty())value="ProbRAW";
                for(const auto &[id,setting]:signatureSettings)
                    if(field->objectName()==id)ini.setValue(setting,value);
            }
            ini.setValue("c2pa/alg",algorithm->currentText());
            ini.remove("proof/key_passphrase");
            ini.remove("c2pa/key_passphrase");
            syncSettings(ini);
            activate();
        };
        auto sync=[this,saveSignature]{attempt(saveSignature);};
        for(auto *field:{priv,pub,name,cert,key,agent,tsa})connect(field,&QLineEdit::editingFinished,dlg,sync);
        for(auto *password:{pass,secret})connect(password,&QLineEdit::editingFinished,dlg,[this,activate]{attempt(activate);});
        connect(algorithm,&QComboBox::currentTextChanged,dlg,[sync](const QString&){sync();});
        connect(gen,&QPushButton::clicked,dlg,[=]{
            try{
                const auto files=QJsonDocument::fromJson(text(identity_files(bytes(pass->text()))).toUtf8()).object();
                priv->setText(files["PROOF_KEY"].toString());
                pub->setText(files["PROOF_PUBLIC_KEY"].toString());
                saveSignature();
                auto digest=files["public_key_sha256"].toString();
                if(digest.isEmpty())QMessageBox::information(this,"Identidad Proof existente","Ya existe una identidad local ProbRAW Proof. Se han cargado sus rutas.");
                else QMessageBox::information(this,"Identidad Proof generada","Clave publica SHA-256:\n"+digest);
            }catch(const std::exception &e){
                QMessageBox::warning(this,"Error Proof",QString::fromUtf8(e.what()));
            }
        });
        auto showMonitor=[=](const QString &detected){
            if(automatic->isChecked()&&monitor->text().trimmed().isEmpty())monitor->setText(detected);
            status->setText(text(monitor_status(automatic->isChecked(),bytes(monitor->text()),bytes(detected))));
        };
        migrateDisplayDefaults(windowSettings);
        showMonitor(text(detected_monitor()));
        auto displayChanged=[=,this](bool useManual,bool all=false){
            QSignalBlocker block1(automatic),block2(manual);
            automatic->setChecked(!useManual);
            manual->setChecked(useManual);
            showMonitor(text(detected_monitor()));
            auto &ini=windowSettings;
            ini.setValue("display/color_management_enabled",true);
            ini.setValue("display/manual_override_enabled",useManual);
            ini.setValue("display/monitor_profile",monitor->text().trimmed());
            if(all)savePreviewSettings();
            else syncSettings(ini);
            activate();
            // Replace pending requests too, so an old monitor conversion
            // cannot overwrite the new strip. Preserve selection and scroll.
            for(int row=0;row<files->count();++row){
                const auto path=files->item(row)->data(Qt::UserRole).toString();
                if(!lazyStrip || stripTiles.contains(path))thumbnail(row,path);
            }
            if(loaded)refresh();
        };
        connect(automatic,&QCheckBox::toggled,dlg,[=](bool checked){
            attempt([&]{displayChanged(!checked&&manual->isChecked());});
        });
        connect(manual,&QCheckBox::toggled,dlg,[=](bool checked){
            attempt([&]{displayChanged(checked);});
        });
        connect(monitor,&QLineEdit::editingFinished,dlg,[=]{
            attempt([&]{displayChanged(manual->isChecked());});
        });
        connect(detect,&QPushButton::clicked,dlg,[=]{attempt([&]{
            const auto file=text(detected_monitor());
            if(file.isEmpty()){
                QMessageBox::information(this,"Info","No se pudo detectar automaticamente el perfil ICC del monitor. Seleccionalo manualmente.");
                return;
            }
            monitor->setText(file);
            displayChanged(false);
        });});
        connect(close,&QPushButton::clicked,dlg,&QDialog::hide);
        connect(apply,&QPushButton::clicked,dlg,[=]{attempt([&]{
            saveSignature();
            displayChanged(manual->isChecked(),true);
            statusBar()->showMessage("Configuracion global guardada");
        });});
        dlg->show();
        dlg->raise();
        dlg->activateWindow();
    }
