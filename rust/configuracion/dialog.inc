// Temporary test only. Drive the real controls, including modal responses.
{
    const auto home=qEnvironmentVariable("PROBRAW_HOME");
    const auto user=qEnvironmentVariable("USERPROFILE");
    require(!user.isEmpty() && home==QDir(user).filePath(".probraw")
        && QDir(home).exists(".qa-private") && QApplication::platformName()=="offscreen",
        "Se requiere un directorio de ensayo aislado");
    QJsonObject report;
    QJsonArray messages;
    bool confirmCache=false;
    QTimer answer;
    connect(&answer,&QTimer::timeout,this,[&]{
        if(auto *box=qobject_cast<QMessageBox*>(QApplication::activeModalWidget())){
            auto content=box->text();
            if(box->windowTitle()=="Identidad Proof generada"){
                report["fingerprint"]=content.section('\n',-1);
                content=content.section('\n',0,0);
            }
            messages.append(QJsonArray{box->windowTitle(),content});
            box->button(box->standardButtons().testFlag(QMessageBox::No)?(confirmCache?QMessageBox::Yes:QMessageBox::No):QMessageBox::Ok)->click();
        }
    });
    answer.start(50);
    globalOptions();
    auto *dlg=preferencesDialog;
    require(dlg && !dlg->isModal(),"Se esperaba un diálogo no modal");
    auto *pages=dlg->findChild<QTabWidget*>();
    auto *lang=dlg->findChild<QComboBox*>("interfaceLanguage");
    auto field=[dlg](const char *name){return dlg->findChild<QLineEdit*>(name);};
    auto *monitor=field("monitor");
    auto *signer=field("PROOF_SIGNER_NAME");
    auto *pass=field("proofPassword");
    auto *alg=dlg->findChild<QComboBox*>("C2PA_ALG");
    require(lang && alg && monitor && signer && pass && pages && pages->count()==3,"Faltan controles");
    auto press=[dlg](const QString &name){
        for(auto *b:dlg->findChildren<QPushButton*>())if(b->text()==name){b->click();return;}
        throw std::runtime_error(("Falta "+name).toStdString());
    };
    auto *automatic=dlg->findChild<QCheckBox*>("systemMonitor");
    auto *manual=dlg->findChild<QCheckBox*>("manualMonitor");
    if(!automatic)automatic=dlg->findChild<QCheckBox*>();
    auto capture=[&](const QString &label,int page){
        pages->setCurrentIndex(page);
        pages->tabBar()->setFocus();
        settle();settle();
        QJsonArray fields;
        for(auto *widget:dlg->findChildren<QWidget*>()){
            if(!widget->isVisible())continue;
            const auto cls=QString(widget->metaObject()->className());
            if(!QStringList({"QComboBox","QCheckBox","QLineEdit","QGroupBox","QPushButton","QLabel","QToolButton"}).contains(cls))continue;
            auto p=widget->mapTo(dlg,QPoint(0,0));
            fields.append(QJsonArray{cls,p.x(),p.y(),widget->width(),widget->height()});
        }
        report[label+"_controls"]=fields;
        require(dlg->grab().save(dir.filePath("rust-"+label+".png")),"No se pudo guardar la captura");
    };
    auto state=[&](QString label){
        report[label]=QJsonArray{automatic && automatic->isChecked(),manual && manual->isChecked()};
    };
    QJsonArray names;
    for(int i=0;i<pages->count();++i)names.append(pages->tabText(i));
    report["pages"]=names;
    report["language"]=QJsonArray{lang->count(),lang->isEnabled(),lang->currentData().toString()};
    report["initial_signer"]=signer->text();
    report["initial_algorithm"]=alg->currentText();
    report["masked"]=pass->echoMode()==QLineEdit::Password&&field("certificatePassword")->echoMode()==QLineEdit::Password;
    report["initial_password"]=!pass->text().isEmpty();
    const bool again=qEnvironmentVariableIsSet("PROBRAW_QA_AGAIN");
    if(!again){
        capture("general",0);
        capture("signature",1);
        capture("monitor",2);
        state("initial");
        if(automatic)automatic->click();
        state("system_off");
        monitor->setText("Perfil de prueba.icc");
        emit monitor->editingFinished();
        if(manual)manual->click();
        state("manual");
        capture("manual",2);
        if(automatic)automatic->click();
        state("system");
        capture("system",2);
        if(manual)manual->click();
        const auto cache=QDir(home).filePath("ProbRAW");
        require(QDir(cache).exists("raw-demosaic")&&QDir(cache).exists("thumbnails"),"Faltan datos de ensayo");
        press("Limpiar caché");
        report["cancel_cache"]=QDir(cache).exists("thumbnails")&&QDir(cache).exists("previews")&&QDir(cache).exists("raw-demosaic");
        confirmCache=true;
        press("Limpiar caché");
        confirmCache=false;
        report["clear_cache"]=statusBar()->currentMessage();
        pages->setCurrentIndex(1);
        signer->setText("  Prueba Álvarez  ");
        emit signer->editingFinished();
        alg->setCurrentText("es384");
        field("C2PA_SIGNER_NAME")->setText("  Laboratorio ñ  ");
        field("C2PA_TIMESTAMP_URL")->setText("http://127.0.0.1:1/prueba");
        press("Guardar configuracion");
        press("Cerrar");
        globalOptions();
        report["reopened"]=dlg==preferencesDialog && dlg->isVisible();
        const auto secret=qEnvironmentVariable("PROBRAW_QA_SECRET");
        require(!secret.isEmpty(),"Falta la frase efímera");
        pass->setText(secret);
        emit pass->editingFinished();
        press("Generar identidad local Proof");
        report["secret_retained"]=pass->text()==secret;
        auto pairDigest=[&]{
            QCryptographicHash sha(QCryptographicHash::Sha256);
            for(auto id:{"PROOF_KEY","PROOF_PUBLIC_KEY"}){
                QFile f(field(id)->text());
                require(f.open(QIODevice::ReadOnly)&&sha.addData(&f),"Falta una clave");
            }
            return sha.result();
        };
        auto first=pairDigest();
        press("Generar identidad local Proof");
        report["stable_pair"]=first==pairDigest();
        report["identity_paths"]=!field("PROOF_KEY")->text().isEmpty()&&!field("PROOF_PUBLIC_KEY")->text().isEmpty();
        report["generated_name"]=QFileInfo(field("PROOF_KEY")->text()).fileName();
    }else{
        state("restored");
        report["restored_path"]=monitor->text();
        report["identity_paths"]=!field("PROOF_KEY")->text().isEmpty()&&!field("PROOF_PUBLIC_KEY")->text().isEmpty();
        report["restored_tsa"]=field("C2PA_TIMESTAMP_URL")->text();
        report["restored_agent"]=field("C2PA_SIGNER_NAME")->text();
    }
    answer.stop();
    report["messages"]=messages;
    press("Cerrar");
    QFile output(dir.filePath(again?"rust-reopen.json":"rust.json"));
    require(output.open(QIODevice::NewOnly|QIODevice::WriteOnly),"No se pudo crear el resultado");
    output.write(QJsonDocument(report).toJson());
    return;
}
