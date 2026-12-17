{
    require(testAttribute(Qt::WA_DontShowOnScreen) && QApplication::platformName()=="offscreen"
        && QDir(sample).exists(".qa-mandos"),"La prueba requiere una carpeta aislada");
    QApplication::setActiveWindow(this);
    settle();
    QJsonObject states;
    auto photo=QDir(sample).absoluteFilePath("Originales/Carta.tiff");
    openImage(photo);
    finishImage(true);
    paintFrame(true);
    for(int i=0;i<20 && progress.showingResult();++i)settle();
    require(tabs->currentIndex()==1 && files->count()>0 && !progress.showingResult(),"Falta la foto de prueba");
    thumbnails.waitForDone();
    QCoreApplication::sendPostedEvents(this,QEvent::MetaCall);
    right->setCurrentIndex(2);
    settle();
    auto *sharp=right->findChild<QSlider*>("slider_sharpen");
    auto *radius=right->findChild<QSlider*>("slider_radius");
    require(sharp && radius && sharp->isEnabled(),"Faltan los mandos de nitidez");
    auto areaFor=[](QWidget *target) -> QScrollArea *{
        for(auto *parent=target->parentWidget();parent;parent=parent->parentWidget())
            if(auto *area=qobject_cast<QScrollArea*>(parent))return area;
        return nullptr;
    };
    auto measure=[&](QWidget *target){
        auto pt=target->rect().center();
        auto *child=childAt(target->mapTo(this,pt));
        const auto visible=target->visibleRegion().boundingRect();
        return QJsonArray{
            target->hasFocus() || target->isAncestorOf(QApplication::focusWidget()),
            child==target || target->isAncestorOf(child),
            visible.width(),visible.height(),target->width(),target->height()};
    };
    auto *bottom=detail.profiles.actions.last();
    QJsonObject sizes;
    const QList<QWidget*> controls={detail.actions.first(),detail.mmX,detail.mmY,detail.pitch,
        sharp,radius,detail.sliders.values.last().slider,detail.precision,detail.reset,bottom};
    for(const int height:{700,768,810,835,850,858,874,890,900,930,960,1020}){
        resize(1280,height);
        settle();
        auto *area=areaFor(sharp);
        require(area && area->isVisible(),"Sin zona de desplazamiento");
        QJsonObject stats;
        stats["compact"]=bool(areaFor(detail.pitch));
        stats["plot"]=detail.tabs->height();
        stats["height"]=area->viewport()->height();
        stats["panel"]=right->currentWidget()->height();
        stats["width"]=area->viewport()->width();
        stats["extra"]=area->horizontalScrollBar()->maximum();
        stats["rows"]=detail.actions.last()->y()-detail.actions.first()->y();
        QJsonArray access;
        for(auto *control:controls){
            control->setFocus(Qt::TabFocusReason);
            QCoreApplication::processEvents();
            access.append(measure(control));
        }
        stats["access"]=access;
        QJsonArray walk;
        detail.actions.first()->setFocus();
        QCoreApplication::processEvents();
        for(int i=0;i<50;++i){
            QWidget *w=QApplication::focusWidget();
            if(!w || !right->isAncestorOf(w))break;
            walk.append(measure(w));
            if(w==bottom)break;
            for(auto type:{QEvent::KeyPress,QEvent::KeyRelease}){
                QKeyEvent key(type,Qt::Key_Tab,Qt::NoModifier);
                if(QApplication::focusWidget())QApplication::sendEvent(QApplication::focusWidget(),&key);
            }
            QCoreApplication::processEvents();
        }
        stats["walk"]=walk;
        stats["last"]=bottom->hasFocus();
        sizes[QString::number(height)]=stats;
    }
    states["sizes"]=sizes;
    right->setCurrentIndex(3);
    auto *rawArea=areaFor(decode.edge);
    require(rawArea,"Falta el panel RAW");
    QJsonObject widths;
    for(int requested:{370,280,320,360,380,420,520,680,930,371}){
        resize(1800,900);
        resetLayout();
        split->setSizes({260,split->width()-260-requested-2*split->handleWidth(),requested});
        settle();
        auto *vp=rawArea->viewport();
        auto *page=rawArea->widget();
        auto *h=rawArea->horizontalScrollBar();
        auto *v=rawArea->verticalScrollBar();
        auto capture=[&](QString tag){
            if(requested==370 || requested==280 || requested==930)
                require(rawArea->grab().save(dir.filePath(QString("rust-%1-%2.png").arg(requested).arg(tag))),"Captura");
        };
        QJsonObject info;
        h->setValue(0);v->setValue(0);
        QCoreApplication::processEvents();
        capture("start");
        info["dim"]=QJsonArray{right->width(),vp->width(),page->width(),page->height(),h->maximum(),v->maximum()};
        QJsonArray boxes;
        for(auto *w:page->findChildren<QWidget*>()){
            if(!w->isVisibleTo(page) || w->window()!=this)continue;
            QString name;
            if(auto *button=qobject_cast<QAbstractButton*>(w))name=button->text();
            else if(auto *label=qobject_cast<QLabel*>(w))name=label->text().left(64);
            else if(qobject_cast<QLineEdit*>(w) && !qobject_cast<QAbstractSpinBox*>(w->parentWidget()))name="edit";
            else if(qobject_cast<QComboBox*>(w))name="combo";
            else if(qobject_cast<QAbstractSpinBox*>(w))name="spin";
            else continue;
            if(name.isEmpty())continue;
            const QRect box(w->mapTo(page,QPoint()),w->size());
            boxes.append(QJsonArray{w->metaObject()->className(),name,box.x(),box.y(),box.width(),box.height(),
                w->sizeHint().width(),w->heightForWidth(w->width()),w->minimumSizeHint().width()});
        }
        info["boxes"]=boxes;
        v->setValue(v->maximum());
        capture("end");
        v->setValue(0);
        QJsonArray walk;
        recipePath->setFocus();
        QCoreApplication::processEvents();
        for(int i=0;i<60;++i){
            auto *w=QApplication::focusWidget();
            if(!w || !page->isAncestorOf(w))break;
            auto step=measure(w);
            step.append(QString(w->metaObject()->className()));
            step.append(h->value());
            walk.append(step);
            if(w==exportLog)break;
            for(auto type:{QEvent::KeyPress,QEvent::KeyRelease}){
                QKeyEvent key(type,Qt::Key_Tab,Qt::NoModifier);
                QApplication::sendEvent(w,&key);
            }
            QCoreApplication::processEvents();
        }
        info["walk"]=walk;
        info["last"]=exportLog->hasFocus();
        widths[QString::number(requested)]=info;
    }
    states["raw"]=widths;
    resetLayout();

    resize(1440,768);
    settle();
    QJsonObject wheels;
    auto roll=[&](int tab, QString name, QWidget *field, auto read){
        right->setCurrentIndex(tab);
        settle();
        auto *area=areaFor(field);
        require(area && area->isVisible(),"No se puede desplazar el campo de la prueba");
        auto *scroll=area->verticalScrollBar();
        auto *combo=qobject_cast<QComboBox*>(field);
        auto *spin=qobject_cast<QAbstractSpinBox*>(field);
        for(bool focused:{false,true}){
            if(focused)field->setFocus(Qt::TabFocusReason);
            else right->tabBar()->setFocus(Qt::TabFocusReason);
            area->ensureWidgetVisible(field);
            settle();
            if(spin)area->ensureVisible(field->mapTo(area->widget(),QPoint(field->width()-8,0)).x(),field->mapTo(area->widget(),field->rect().center()).y(),14,24);
            const auto local=spin?QPoint(field->width()-8,8):field->rect().center();
            auto point=field->mapTo(this,local);
            auto *hit=childAt(point);
            QJsonObject s;
            s["access"]=measure(field);
            s["hit"]=hit?QString(hit->metaObject()->className()):QString();
            s["enabled"]=field->isEnabled();
            const int delta=(field==sharp || field==detail.pitch || field==decode.edge)?120:-120;
            s["delta"]=delta;
            auto original=read();
            auto before=scroll->value();
            auto photoBefore=text(editor.photo_state());
            QWheelEvent e(point,field->mapToGlobal(local),QPoint(),QPoint(0,delta),
                Qt::NoButton,Qt::NoModifier,Qt::NoScrollPhase,false);
            QApplication::sendEvent(windowHandle(),&e);
            settle();
            s["values"]=QJsonArray{original,read()};
            s["scroll"]=QJsonArray{before,scroll->value(),scroll->maximum()};
            s["focus"]=field->hasFocus();
            s["accepted"]=e.isAccepted();
            s["edited"]=photoBefore!=text(editor.photo_state());
            if(combo)s["count"]=combo->count();
            if(spin)s["field"]=spin->text();
            wheels[name+(focused?"-focus":"-hover")]=s;
        }
    };
    roll(2,"sharp",sharp,[&]{return sharp->value();});
    roll(2,"radius",radius,[&]{return radius->value();});
    roll(2,"pitch",detail.pitch,[&]{return detail.pitch->value();});
    roll(1,"tint",colors.tint,[&]{return colors.tint->value();});
    roll(1,"light",colors.light,[&]{return colors.light->currentIndex();});
    roll(1,"vibrance",colors.sliders.values.first().slider,[&]{return colors.sliders.values.first().slider->value();});
    roll(3,"edge",decode.edge,[&]{return decode.edge->value();});
    states["wheel"]=wheels;
    QFile outFile(dir.filePath("rust.json"));
    require(outFile.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
    outFile.write(QJsonDocument(states).toJson());
    return;
}
