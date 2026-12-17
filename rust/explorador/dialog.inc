    if(root.exists(".qa-browser-menu")){
        require(tree->contextMenuPolicy()==Qt::CustomContextMenu,"Falta el menú del árbol");
        activate(root.absolutePath(),false);
        setDirectory(root.filePath("01_ORG/otras"),true);
        tabs->setCurrentIndex(1);
        right->setCurrentIndex(3);
        auto waitView=[&]{for(int i=0;i<8;++i)settle();};
        waitView();
        snapshot("larga");
        auto enter=[&](const QString &name){
            auto idx=fs->index(root.filePath(name));
            require(idx.isValid(),"Falta la carpeta de la prueba");
            tree->setCurrentIndex(idx);
            tree->clicked(idx);
            waitView();
        };
        enter("01_ORG");
        snapshot("originales");
        auto test=[&](QString label,QString target,bool ok,bool trigger,bool remove){
            QPoint pos(-1,-1);
            if(!target.isEmpty()){
                auto idx=fs->index(root.filePath(target));
                tree->scrollTo(idx);
                settle();
                pos=tree->visualRect(idx).center();
                require(idx.isValid() && tree->indexAt(pos)==idx,"La fila de prueba no es visible");
            }
            QJsonObject observation;
            QJsonArray calls;
            openDirectoryUrl=[&](const QUrl &url){
                calls.append(QJsonArray{url.isLocalFile(),QDir::toNativeSeparators(url.toLocalFile())});
                return ok;
            };
            statusBar()->clearMessage();
            QTimer::singleShot(150,this,[&]{
                auto *menu=qobject_cast<QMenu*>(QApplication::activePopupWidget());
                if(!menu)qFatal("Falta el menú de directorios");
                if(menu->actions().size()!=1)qFatal("Acciones inesperadas");
                auto *action=menu->actions().first();
                menu->setActiveAction(action);
                observation["text"]=action->text();
                observation["enabled"]=action->isEnabled();
                if(!menu->grab().save(dir.filePath("rust-menu-"+label+".png")))qFatal("Falta la captura de menú");
                if(remove&&!root.rmdir("vacia"))qFatal("Falta la carpeta temporal");
                if(trigger && action->isEnabled())action->trigger();
                menu->close();
            });
            tree->customContextMenuRequested(pos);
            observation["calls"]=calls;
            observation["status"]=statusBar()->currentMessage();
            observation["selected"]=QDir::toNativeSeparators(fs->filePath(tree->currentIndex()));
            observation["active"]=folder->text();
            states[label]=observation;
            openDirectoryUrl={};
        };
        test("elegida","Directorio ñ",true,true,false);
        test("cancelar","02_DRV",true,false,false);
        test("fallida","",false,true,false);
        enter("vacia");
        test("retirada","vacia",true,true,true);
        test("ausente","",true,false,false);
        disconnect(changed);
        answer.stop();
        QFile f(dir.filePath("rust.json"));
        require(f.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
        f.write(QJsonDocument(states).toJson());
        return;
    }
