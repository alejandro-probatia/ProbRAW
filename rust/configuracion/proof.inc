        if(manual){
            auto *generate=static_cast<QPushButton*>(nullptr);
            for(auto *b:dlg->findChildren<QPushButton*>())if(b->text()=="Generar identidad local Proof")generate=b;
            require(generate!=nullptr,"Falta el botón Proof");
            proofPass->setText(qEnvironmentVariable("QA_PASSWORD"));
            QTimer answer;
            connect(&answer,&QTimer::timeout,dlg,[&]{
                if(auto *box=qobject_cast<QMessageBox*>(QApplication::activeModalWidget())){
                    measured["generated"]=box->windowTitle();
                    box->button(QMessageBox::Ok)->click();
                }
            });
            answer.start(50);
            generate->click();
            answer.stop();
            require(measured["generated"].toString()=="Identidad Proof generada","No se generó la clave de prueba");
            QFile pem(field("PROOF_KEY")->text());
            require(pem.open(QIODevice::ReadOnly)&&pem.readLine().startsWith("-----BEGIN ENCRYPTED PRIVATE KEY-----"),"La clave no está cifrada");
            measured["encrypted_proof"]=true;
        }
