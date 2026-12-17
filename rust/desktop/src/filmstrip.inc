    QStringList selectedCharts;
    QLabel *chartSelection=nullptr;
    void setChartSelection(QStringList paths){
        paths.removeDuplicates();
        paths.sort();
        selectedCharts=paths;
        if(!chartSelection)return;
        if(paths.isEmpty()){
            chartSelection->setText("Referencias colorimétricas: todas las compatibles de la carpeta indicada");
            return;
        }
        references->setText(QDir::toNativeSeparators(QFileInfo(paths.first()).absolutePath()));
        QStringList names;
        for(const auto &path:paths.mid(0,4))names<<QFileInfo(path).fileName();
        chartSelection->setText(QString("Referencias colorimétricas seleccionadas: %1 · %2").arg(paths.size()).arg(names.join(", ")));
        statusBar()->showMessage(QString("Referencias colorimétricas seleccionadas: %1").arg(paths.size()));
    }

    // Keep the existing item and its selection when an old project directory
    // has moved. Retire its asynchronous thumbnail before changing the path.
    QString stripPath(QListWidgetItem *item) {
        if(!item)return {};
        const auto old=item->data(Qt::UserRole).toString();
        if(old.isEmpty() || QFileInfo(old).isFile())return old;
        const auto path=QDir::fromNativeSeparators(text(relocated_path(bytes(old),false)));
        if(path.isEmpty())return old;
        stripTiles.remove(old);
        item->setData(Qt::UserRole,path);
        item->setData(Qt::UserRole+1,{});
        item->setData(Qt::UserRole+2,int(thumbnail_badges(bytes(path))));
        item->setToolTip(path);
        item->setIcon({});
        if(lazyStrip)stripDelay.start(60);
        else {
            setThumbnail(item);
            thumbnail(files->row(item),path);
        }
        return path;
    }

    QStringList selectedPaths(bool raw=false) {
        QStringList paths;
        for(auto *item:files->selectedItems()){
            const auto path=stripPath(item);
            if(!raw||rawFilters.contains("*."+QFileInfo(path).suffix().toLower()))paths<<path;
        }
        return paths;
    }

    void pasteThumbnails(bool live) {
        const auto paths=selectedPaths(true);
        if(paths.isEmpty()){
            QMessageBox::information(this,"Info",live?"Selecciona uno o más RAW para guardar un perfil básico.":"Selecciona uno o más RAW de destino.");
            return;
        }
        rust::Vec<rust::String> targets;
        for(const auto &path:paths)targets.push_back(bytes(path));
        const auto count=editor.paste_thumbnails(std::move(targets),live);
        if(paths.contains(current)&&!live)openImage(current);
        statusBar()->showMessage(QString("Ajustes aplicados a %1 imágenes").arg(count));
    }

    void thumbnailMenu(QPoint pos) {
        if(auto *item=files->itemAt(pos);item&&!item->isSelected()){
            files->setCurrentItem(item,QItemSelectionModel::ClearAndSelect);
        }
        QMenu options(this);
        menu(&options,"Guardar ajustes actuales en imagen",{},[this]{pasteThumbnails(true);});
        auto *copy=options.addMenu("Copiar ajustes");
        const QStringList kinds{"all","icc","color_contrast","detail","raw_export"};
        const QStringList labels{"Todos los ajustes aplicados","Perfil ICC","Color y contraste","Nitidez","RAW / exportación"};
        for(int i=0;i<kinds.size();++i){
            if(i==1)copy->addSeparator();
            menu(copy,labels[i],{},[this,kind=kinds[i]]{
                auto paths=selectedPaths(true);
                if(paths.isEmpty()){
                    QMessageBox::information(this,"Info","Selecciona un RAW con ajustes guardados.");
                    return;
                }
                editor.copy_thumbnail(bytes(paths.first()),bytes(kind));
                statusBar()->showMessage("Ajustes copiados");
            });
        }
        menu(&options,"Pegar ajustes copiados",{},[this]{pasteThumbnails(false);})->setEnabled(editor.has_thumbnail());
        options.addSeparator();
        menu(&options,"Usar como referencia colorimétrica",{},[this]{
            auto paths=selectedPaths(true);
            if(paths.isEmpty()){
                QMessageBox::information(this,"Info","Selecciona una o más capturas RAW/DNG como referencias colorimétricas.");
                return;
            }
            setChartSelection(paths);
        });
        menu(&options,"Comparar MTF de selección",{},[this]{compareMtf(selectedPaths());})->setEnabled(files->selectedItems().size()==2);
        menu(&options,"Anadir a cola",{},[this]{changeQueue("add");});
        options.exec(files->mapToGlobal(pos));
    }
