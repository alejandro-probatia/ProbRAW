// Injected in a disposable copy of the real window. Only Qt's offscreen backend
// and generated inputs are eligible for the destructive reference tests.
{
    const QDir root(sample);
    require(root.exists(".qa-monitor") && root.exists(".qa-mtf") &&
        QApplication::platformName()=="offscreen","Solo en prueba MTF aislada");
    QCoreApplication::setAttribute(Qt::AA_DontUseNativeDialogs);
    QApplication::setCursorFlashTime(0);
    QFile plan(root.filePath(".qa-mtf"));
    require(plan.open(QIODevice::ReadOnly),"Falta el recorrido de prueba");
    resize(1440,960);
    activate(root.absolutePath(),false);
    setDirectory(root.filePath("01_ORG"),true);
    tabs->setCurrentIndex(1);
    right->setCurrentIndex(2);
    auto wait=[&](int minimum=560){
        QElapsedTimer watch;
        watch.start();
        do {
            QCoreApplication::processEvents();
            QThread::msleep(8);
        }while((watch.elapsed()<minimum || !pending.isEmpty() || rendering ||
                editor.decoding() || thumbnails.activeThreadCount() || selectionDelay.isActive() ||
                mtfTimer.isActive() || autosave.isActive()) && watch.elapsed()<65000);
        require(watch.elapsed()<65000,"Tarea pendiente en el visor");
    };
    auto choose=[&](QString name){
        for(int i=0;i<files->count();++i)
            if(QFileInfo(files->item(i)->data(Qt::UserRole).toString()).fileName()==name){
                files->setCurrentRow(i,QItemSelectionModel::ClearAndSelect);
                return;
            }
        throw std::runtime_error("Falta la imagen de prueba");
    };
    auto send=[&](QWidget *target,QEvent::Type type,QPoint pt){
        QMouseEvent mouse(type,pt,target->mapToGlobal(pt),type==QEvent::MouseMove?Qt::NoButton:Qt::LeftButton,
            type==QEvent::MouseButtonRelease?Qt::NoButton:Qt::LeftButton,Qt::NoModifier);
        QApplication::sendEvent(target,&mouse);
    };
    auto rect=[&](QWidget *w){
        const auto p=w->mapTo(this,QPoint());
        return QJsonArray{p.x(),p.y(),w->width(),w->height()};
    };
    auto store=[&](QString name,const QByteArray &v){
        QFile f(dir.filePath("rust-"+name));
        require(f.open(QIODevice::WriteOnly|QIODevice::NewOnly)&&f.write(v)==v.size(),"Error al escribir prueba");
    };
    QJsonObject states;
    int hits=0;
    for(auto *b:detail.actions)connect(b,&QPushButton::clicked,&plan,[&]{++hits;});
    wait();
    for(const auto item:QJsonDocument::fromJson(plan.readAll()).array()){
        const auto cmd=item.toObject();
        auto label=cmd["label"].toString();
        if(cmd.contains("photo"))choose(cmd["photo"].toString());
        if(cmd.contains("width")){
            resize(1800,1020);
            QCoreApplication::processEvents();
            int b=cmd["width"].toInt();
            split->setSizes({260,split->width()-260-b-2*split->handleWidth(),b});
        }
        if(cmd.contains("tab"))detail.tabs->setCurrentIndex(cmd["tab"].toInt());
        if(cmd.contains("pitch"))detail.pitch->setValue(cmd["pitch"].toDouble());
        if(cmd.contains("edit")){
            auto edit=cmd["edit"].toObject();
            for(auto &b:detail.sliders.values)
                if(edit.contains(b.key))b.slider->setValue(edit[b.key].toInt());
        }
        if(cmd["actual"].toBool())actualPixels();
        if(!cmd["immediate"].toBool())wait(cmd.contains("photo")?1000:240);
        if(cmd["drag"].toBool()){
            auto *target=viewer->viewport();
            const auto center=QPoint(target->width()/2,target->height()/2);
            send(target,QEvent::MouseButtonPress,center-QPoint(50,50));
            send(target,QEvent::MouseMove,center+QPoint(49,49));
            send(target,QEvent::MouseButtonRelease,center+QPoint(49,49));
            wait();
        }
        const int before=hits;
        QJsonArray prompts;
        QJsonObject dialog;
        bool picked=false,timeout=false;
        QElapsedTimer watch;
        watch.start();
        QTimer answer;
        connect(&answer,&QTimer::timeout,this,[&]{
            auto *active=QApplication::activeModalWidget();
            if(!active)return;
            if(watch.elapsed()>12500){timeout=true;active->close();return;}
            if(auto *box=qobject_cast<QMessageBox*>(active)){
                prompts.append(QJsonArray{box->windowTitle(),box->text()});
                auto *btn=box->button(cmd["confirm"].toBool()?QMessageBox::Yes:QMessageBox::No);
                if(btn)btn->click();else box->accept();
                return;
            }
            if(auto *picker=qobject_cast<QFileDialog*>(active)){
                if(picked){if(!prompts.isEmpty()&&!cmd["confirm"].toBool())picker->reject();return;}
                picked=true;
                dialog={{"title",picker->windowTitle()},{"proposed",picker->selectedFiles().value(0)},
                        {"filter",picker->selectedNameFilter()}};
                const auto target=cmd["path"].toString();
                if(target.isEmpty()){picker->reject();return;}
                if(!QDir::isRelativePath(target)||target.contains("..")){timeout=true;picker->reject();return;}
                auto *line=picker->findChild<QLineEdit*>("fileNameEdit");
                if(!line){timeout=true;picker->reject();return;}
                line->setText(root.filePath(target));
                QTimer::singleShot(0,picker,[picker]{static_cast<QDialog*>(picker)->accept();});
                return;
            }
            QJsonArray names;
            if(auto *tabs=active->findChild<QTabWidget*>())
                for(int i=0;i<tabs->count();++i)names.append(tabs->tabText(i));
            dialog={{"title",active->windowTitle()},{"tabs",names}};
            active->close();
        });
        if(cmd.contains("button")){
            answer.start(9);
            auto *b=detail.actions.at(cmd["button"].toInt());
            const auto center=b->rect().center();
            send(b,QEvent::MouseButtonPress,center);
            send(b,QEvent::MouseButtonRelease,center);
            wait(cmd["immediate"].toBool()?1250:320);
            answer.stop();
        }
        if(cmd["button"].toInt(-1)==4)
            store(label+".txt",QApplication::clipboard()->text().toUtf8());
        const auto path=cmd["path"].toString();
        if(!path.isEmpty() && !path.contains("..") && QDir::isRelativePath(path)){
            QFile f(root.filePath(path));
            if(f.open(QIODevice::ReadOnly))store(label+".bin",f.readAll());
        }
        QJsonArray buttons,levels;
        for(auto *b:detail.actions){
            const auto hint=b->sizeHint();
            const int ink=b->fontMetrics().horizontalAdvance(b->text())+(b->icon().isNull()?0:b->iconSize().width()+4);
            buttons.append(QJsonObject{{"text",b->text()},{"rect",rect(b)},{"hint",hint.width()},{"ink",ink},
                {"visible",b->isVisible()},{"enabled",b->isEnabled()},{"checked",b->isChecked()},
                {"full",b->visibleRegion().contains(b->rect())}});
        }
        for(auto *w:QList<QWidget*>{this,tabs,split,right,right->currentWidget(),detail.tabs})
            levels.append(QJsonArray{w->width(),w->height(),w->minimumSizeHint().width(),w->minimumSizeHint().height()});
        QJsonArray table;
        for(int i=0;i<detail.metrics->rowCount();++i)
            table.append(QJsonArray{detail.metrics->item(i,0)->text(),detail.metrics->item(i,1)->text()});
        states[label]=QJsonObject{{"buttons",buttons},{"levels",levels},{"graph",rect(detail.tabs)},
            {"pitch",rect(detail.pitch)},{"slider",rect(detail.sliders.values.first().slider)},
            {"hits",hits-before},{"dialogs",dialog},{"messages",prompts},{"zoom",viewer->scaleText->text()},
            {"status",statusBar()->currentMessage()},{"source",QFileInfo(current).fileName()},
            {"root",fs->filePath(tree->rootIndex())},{"selected",fs->filePath(tree->currentIndex())},
            {"metrics",table},{"hint",detail.diagnostics->text()}};
        require(grab().save(dir.filePath("rust-"+label+".png")),"Falta la captura");
        require(!timeout,"Fallo del diálogo MTF");
    }
    QFile outFile(dir.filePath("rust.json"));
    require(outFile.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
    outFile.write(QJsonDocument(states).toJson());
    return;
}
