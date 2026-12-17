
// The two public programs are unmodified. This block runs in the QA copy only.
right->setCurrentIndex(3);
resize(1800,900);
resetLayout();
decode.edge->setValue(0);
settle();
recipePath->setText("Pruebas/Receta 01.yml");
recipePath->setCursorPosition(0);
right->tabBar()->setFocus();
settle();
auto *method=decode.method;
auto *methodGrid=qobject_cast<QGridLayout*>(method->parentWidget()->layout());
auto *pathGrid=qobject_cast<QGridLayout*>(recipePath->parentWidget()->layout());
require(methodGrid && pathGrid,"Falta la rejilla RAW");
auto buttons=rawArea->widget()->findChildren<QPushButton*>();
auto action=[&](QString title)->QPushButton*{
    for(auto *w:buttons)if(w->text()==title)return w;
    return nullptr;
};
auto *load=action("Cargar receta"),*save=action("Guardar receta"),*reset=action("Receta por defecto");
require(load && save && reset,"Botones de receta");
auto rect=[&](QWidget *w){
    auto pt=w->mapTo(rawArea->widget(),QPoint());
    return QJsonArray{pt.x(),pt.y(),w->width(),w->height()};
};
QJsonArray methods;
auto *model=qobject_cast<QStandardItemModel*>(method->model());
require(model,"Modelo de métodos");
for(int i=0;i<method->count();++i)methods.append(QJsonArray{method->itemData(i).toString(),method->itemText(i),model->item(i)->isEnabled()});
states["methods"]=methods;
QJsonArray series;
auto layoutBefore=text(editor.recipe_json());
for(int width:{370,280,320,360,371,380,420,465,470,520,640,680,930,370}){
    split->setSizes({260,split->width()-260-width-2*split->handleWidth(),width});
    rawArea->verticalScrollBar()->setValue(0);
    rawArea->horizontalScrollBar()->setValue(0);
    settle();
    auto *page=rawArea->widget();
    auto *view=rawArea->viewport();
    QJsonObject entry{{"width",right->width()},{"viewport",view->width()},{"page",page->width()},
        {"scroll",rawArea->horizontalScrollBar()->maximum()},{"height",page->height()},
        {"recipe",rect(recipePath)},{"method",rect(method)},{"border",rect(decode.edge)},
        {"color",rect(decode.suppress)},{"four",rect(decode.four)},{"black",rect(decode.black)},
        {"compression",rect(decode.compression)},{"workers",rect(decode.workers)}};
    QJsonArray controls;
    for(auto *b:{load,save,reset}){
        auto *hit=childAt(b->mapTo(this,b->rect().center()));
        controls.append(QJsonObject{{"box",rect(b)},{"label",b->text()},{"tooltip",b->toolTip()},
            {"name",b->accessibleName()},{"hit",hit==b},{"active",b->isEnabled()},{"min",b->minimumSizeHint().width()},
            {"full",b->sizeHint().width()}});
    }
    entry["buttons"]=controls;
    for(auto *tool:recipePath->findChildren<QToolButton*>()){
        if(!tool->isVisible())continue;
        entry["clear"]=QJsonArray{rect(tool),tool->visibleRegion().boundingRect().width(),
            tool->visibleRegion().boundingRect().height(),childAt(tool->mapTo(this,tool->rect().center()))==tool};
    }
    entry["edgeValue"]=decode.edge->value();
    entry["methodId"]=method->currentData().toString();
    QJsonArray labels;
    for(auto *label:method->parentWidget()->findChildren<QLabel*>()){
        labels.append(QJsonArray{label->text(),rect(label),label->wordWrap(),label->heightForWidth(label->width()),
                                 label->fontMetrics().horizontalAdvance(label->text())});
    }
    entry["labels"]=labels;
    const auto name=QString("panel-%1.png").arg(series.size());
    require(rawArea->grab().save(dir.filePath(name)),"Captura RAW");
    entry["file"]=name;
    series.append(entry);
}
states["series"]=series;
require(layoutBefore==text(editor.recipe_json()),"El tamaño cambió la receta");
QJsonArray switches;
for(const auto &row:methods){
    auto data=row.toArray();
    if(!data[2].toBool())continue;
    const auto id=data[0].toString();
    auto index=method->findData(id);
    require(index>=0,"Método perdido");
    method->setCurrentIndex(index);
    method->activated(index);
    settle();
    const auto recipe=QJsonDocument::fromJson(text(editor.recipe_json()).toUtf8()).object();
    switches.append(QJsonArray{id,method->currentData().toString(),recipe["demosaic_algorithm"],
        method->currentText(),method->toolTip(),decode.edge->isEnabled(),decode.suppress->isEnabled()});
}
states["switches"]=switches;

QJsonArray keys;
method->setFocus(Qt::TabFocusReason);
for(auto key:{Qt::Key_End,Qt::Key_Home}){
    for(auto type:{QEvent::KeyPress,QEvent::KeyRelease}){
        QKeyEvent e(type,key,Qt::NoModifier);
        QApplication::sendEvent(method,&e);
    }
    settle();
    const auto recipe=QJsonDocument::fromJson(text(editor.recipe_json()).toUtf8()).object();
    keys.append(QJsonArray{method->currentData().toString(),recipe["demosaic_algorithm"],method->hasFocus()});
}
states["keys"]=keys;
QString aboutAmaze;
QTimer::singleShot(0,this,[&]{
    for(auto *dlg:findChildren<QDialog*>()){
        if(!dlg->isVisible() || dlg->windowTitle()!="Acerca de ProbRAW")continue;
        for(auto *label:dlg->findChildren<QLabel*>()){
            if(label->text()=="Activo" || label->text()=="No activo (LibRaw)")aboutAmaze=label->text();
        }
        dlg->accept();
    }
});
QJsonObject cachedRelease;
distribution::about(this,cachedRelease);
states["about"]=aboutAmaze;
