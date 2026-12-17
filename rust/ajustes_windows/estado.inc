        QJsonObject sidecars;
        for(auto sub:{"Uno","Dos"}){
            auto folder=QDir(root.filePath(sub));
            for(auto file:folder.entryList({"*.dng.probraw.json"},QDir::Files)){
                QFile part(folder.filePath(file));
                require(part.open(QIODevice::ReadOnly),"Falta mochila");
                auto data=QJsonDocument::fromJson(part.readAll()).object();
                sidecars[QString(sub)+"/"+file.section(".probraw",0,0)]=data;
            }
        }
        end["sidecars"]=sidecars;
        QJsonArray rows;
        for(int i=0;i<files->count();++i){
            auto *item=files->item(i);
            rows.append(QJsonObject{{"path",local(item->data(Qt::UserRole).toString())},
                {"badges",item->data(Qt::UserRole+2).toInt()},{"selected",item->isSelected()}});
        }
        end["strip"]=rows;
