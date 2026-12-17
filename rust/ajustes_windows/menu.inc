        if(cmd.contains("extend")){
            for(auto index:cmd["extend"].toArray()){
                auto *item=files->item(index.toInt());
                require(item,"Destino ausente");
                item->setSelected(true);
            }
        }
        if(cmd.contains("early"))slider->setValue(cmd["early"].toInt());
        auto when=state();
        if(cmd.contains("context")){
            auto *item=files->currentItem();
            require(item && item->isSelected(),"Falta la miniatura");
            files->scrollToItem(item);
            const auto where=files->visualItemRect(item).center();
            const auto request=cmd["context"].toString();
            require(files->itemAt(where)==item,"Miniatura equivocada");
            bool triggered=false;
            QTimer choose;
            connect(&choose,&QTimer::timeout,this,[&]{
                auto *options=qobject_cast<QMenu*>(QApplication::activePopupWidget());
                if(!options)return;
                choose.stop();
                auto find=[&](QMenu *menu){
                    for(auto *action:menu->actions())
                        if(action->text().remove('&')==request)return action;
                    return static_cast<QAction*>(nullptr);
                };
                QAction *wanted=find(options);
                if(!wanted){
                    for(auto *branch:options->actions())
                        if(branch->menu() && (wanted=find(branch->menu())))break;
                }
                options->close();
                if(wanted && wanted->isEnabled()){
                    triggered=true;
                    wanted->trigger();
                }
            });
            choose.start(1);
            files->customContextMenuRequested(where);
            require(triggered,"No se pudo ejecutar la orden contextual");
        }
        if(mode=="saveSession")session.save->click();
        if(mode=="reopen"){
            activate(root.filePath("probraw_session"),false);
            tabs->setCurrentIndex(1);
            batchOutput->setText(dir.filePath("Entregas"));
        }
