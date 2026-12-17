// Instrumented copy only. Run with generated files, the offscreen backend and a private home.
{
    const QDir root(sample);
    require(root.exists(".qa-monitor") && root.exists(".escala") &&
        QApplication::platformName()=="offscreen" && testAttribute(Qt::WA_DontShowOnScreen),"Solo en el ensayo 1:1");
    QFile plan(root.filePath(".escala"));
    require(plan.open(QIODevice::ReadOnly),"Falta la secuencia");
    resize(1800,1020);
    activate(root.absolutePath(),false);
    setDirectory(root.filePath("01_ORG"),true);
    tabs->setCurrentIndex(1);
    right->setCurrentIndex(0);
    left->setCurrentIndex(0);
    auto wait=[&](int delay){
        QElapsedTimer watch;
        watch.start();
        do {
            QCoreApplication::processEvents();
            QThread::msleep(7);
        }while((watch.elapsed()<delay || !pending.isEmpty() || rendering || editor.decoding() ||
            thumbnails.activeThreadCount() || selectionDelay.isActive() || autosave.isActive() ||
            detailDelay.isActive() || progress.showingResult()) && watch.elapsed()<65000);
        require(watch.elapsed()<65000,"Se agotó la espera del visor");
    };
    overlay->setChecked(false); // Measure the photograph without clipping colours.
    const auto buttons=toolbar->findChildren<QToolButton*>();
    require(buttons.size()==14,"Falta la barra");
    auto click=[&](int i){
        auto *button=buttons.at(i);
        const auto point=button->rect().center();
        auto *target=childAt(button->mapTo(this,point));
        require(target==button && button->isEnabled(),"Pulsación inaccesible");
        int fired=0;
        auto link=connect(button,&QToolButton::clicked,this,[&]{++fired;});
        for(auto event:{QEvent::MouseButtonPress,QEvent::MouseButtonRelease}){
            QMouseEvent mouse(event,point,button->mapToGlobal(point),Qt::LeftButton,
                event==QEvent::MouseButtonRelease?Qt::NoButton:Qt::LeftButton,Qt::NoModifier);
            QApplication::sendEvent(target,&mouse);
        }
        disconnect(link);
        require(fired==1,"El botón no recibió la pulsación");
    };
    auto pixels=[](const QImage &img){
        auto data=img.convertToFormat(QImage::Format_RGB888);
        QCryptographicHash hash(QCryptographicHash::Sha256);
        for(int y=0;y<data.height();++y)
            hash.addData(QByteArray::fromRawData(reinterpret_cast<const char*>(data.constScanLine(y)),3*data.width()));
        return QString::fromLatin1(hash.result().toHex());
    };
    auto measure=[&](Viewer *panel){
        const auto image=panel->result();
        const auto port=panel->viewport();
        const auto rendered=port->grab().toImage();
        const auto rect=panel->viewportTransform().mapRect(panel->sceneRect());
        QJsonObject result{{"scale",panel->scaleFactor()},{"draw",QJsonArray{rect.width(),rect.height()}},
            {"image",QJsonArray{image.width(),image.height()}},{"panel",QJsonArray{port->width(),port->height()}},
            {"rgb",pixels(image)},{"display",pixels(rendered)}};
        // For a one-to-one, axis-aligned image the complete visible source region
        // must occur unfiltered. Qt resolves half-pixel origins on the pixel grid.
        if(qFuzzyCompare(panel->scaleFactor(),1.)){
            const auto turn=visualSettings()["geometry"].toObject()["rotation_degrees"].toDouble();
            const auto raw=turn==0?image:image.transformed(QTransform().rotate(turn));
            int minErrors=std::numeric_limits<int>::max(),count=0;
            QJsonArray best;
            for(int x:{int(std::floor(rect.x())),int(std::ceil(rect.x()))})
                for(int y:{int(std::floor(rect.y())),int(std::ceil(rect.y()))}){
                    // Single-view mode draws a one-pixel outline over the photo.
                    const int frame=before->isVisible()?0:1;
                    const auto area=rendered.rect().adjusted(frame,frame,-frame,-frame);
                    const auto roi=area.intersected(QRect(QPoint(x,y),raw.size()));
                    int errors=0;
                    for(int j=roi.top();j<=roi.bottom();++j)
                        for(int k=roi.left();k<=roi.right();++k)
                            errors+=raw.pixel(k-x,j-y)!=rendered.pixel(k,j);
                    if(errors<minErrors){
                        best=QJsonArray{x,y};
                        minErrors=errors;
                        count=roi.width()*roi.height();
                    }
                }
            result["origin"]=best;
            result["pixels"]=count;
            result["different"]=minErrors;
        }
        return result;
    };
    QJsonObject states;
    wait(250);
    for(const auto raw:QJsonDocument::fromJson(plan.readAll()).array()){
        const auto step=raw.toObject();
        if(step.contains("photo")){
            int chosen=-1;
            for(int i=0;i<files->count();++i)
                if(QFileInfo(files->item(i)->data(Qt::UserRole).toString()).fileName()==step["photo"].toString())chosen=i;
            require(chosen>=0,"Falta la foto");
            files->setCurrentRow(chosen,QItemSelectionModel::ClearAndSelect);
        }else if(step.contains("button"))click(step["button"].toInt());
        else if(step.contains("width")){
            int requested=step["width"].toInt();
            split->setSizes({split->width()-2*split->handleWidth()-requested-370,requested,370});
        }else if(step.contains("size")){
            auto size=step["size"].toArray();
            resize(size[0].toInt(),size[1].toInt());
        }
        wait(step.contains("photo")?650:230);
        require(loaded && !viewer->result().isNull(),"Sin imagen");
        QJsonObject state{{"photo",QFileInfo(current).fileName()},{"dual",before->isVisible()},
            {"sides",left->isVisible() && right->isVisible()},{"width",vertical->width()},
            {"window",QJsonArray{width(),height()}},{"zoom",viewer->scaleText->text()},
            {"srgb",pixels(colorimetric)},{"result",measure(viewer)}};
        if(before->isVisible())state["original"]=measure(before);
        auto label=step["label"].toString();
        states[label]=state;
        if(step["capture"].toBool())require(grab().save(dir.filePath("rust-"+label+".png")),"Falta la captura");
    }
    QFile output(dir.filePath("rust.json"));
    require(output.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Ensayo repetido");
    output.write(QJsonDocument(states).toJson());
    return;
}