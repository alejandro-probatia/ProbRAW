        const auto frame=viewer->result().convertToFormat(QImage::Format_RGB888);
        auto viewport=viewer->viewport()->grab().toImage().convertToFormat(QImage::Format_RGB888);
        auto savePixels=[&](const QString &tag,const QImage &data){
            QByteArray rgb;
            rgb.reserve(data.width()*data.height()*3);
            for(int y=0;y<data.height();++y)
                rgb.append(reinterpret_cast<const char*>(data.constScanLine(y)),3*data.width());
            state[tag]=QJsonArray{data.width(),data.height(),QString::fromLatin1(QCryptographicHash::hash(rgb,QCryptographicHash::Sha256).toHex())};
            if(!data.isNull())
                require(data.save(dir.filePath("rust-"+label+"-"+tag+".png")),"Imagen de control ausente");
        };
        savePixels("rgb",frame);
        savePixels("view",viewport);
        state["zoom"]=viewer->scaleText->text();
        state["duration"]=progress.last->text();
        state["recipe"]=QJsonDocument::fromJson(text(editor.recipe_json()).toUtf8()).object();
        state["minimum"]=QJsonArray{minimumWidth(),minimumHeight()};
        state["timer"]=progress.showingResult();
        state["cached"]=editor.preview_cached();
        state["scale"]=viewer->scaleFactor();
        state["sourceSize"]=QJsonArray{detail.image.width(),detail.image.height()};
        state["backup"]=QJsonArray{viewer->sourceFrame.width(),viewer->sourceFrame.height()};
        const auto drawn=viewer->viewportTransform().mapRect(viewer->sceneRect());
        state["draw"]=QJsonArray{drawn.width(),drawn.height()};
        state["histogram"]=qint64(hist->pixelCount());
