// Desktop structure shared with src/probraw/ui/window/layout.py.
// All widgets are parented by the Qt layout that displays them.
#pragma once
#include <QtWidgets/QtWidgets>
#include <cmath>

namespace probraw::ui {
inline QVBoxLayout *column(QWidget *parent, int margin=0, int spacing=6) {
    auto *col=new QVBoxLayout(parent);
    col->setContentsMargins(margin,margin,margin,margin);
    col->setSpacing(spacing);
    return col;
}
template<class Label=QLabel>
inline QLabel *note(const QString &text, const QString &css="color: #d8d8d8;") {
    auto *label=new Label(text);
    label->setTextFormat(Qt::PlainText);
    label->setWordWrap(true);
    label->setStyleSheet("font-size: 12px; "+css);
    return label;
}
inline QScrollArea *scroll(QWidget *panel) {
    auto *area=new QScrollArea;
    area->setFrameShape(QFrame::NoFrame);
    area->setWidgetResizable(true);
    area->setWidget(panel);
    return area;
}
// A wheel gesture over a form belongs to the scroll area until the user
// gives a field focus. Otherwise merely reading the lower controls edits
// the current photograph. Leave the viewer, popups and list views alone.
inline bool scrollFormWheel(QWidget *target,QWheelEvent *wheel) {
    QWidget *field=target;
    // A spin box forwards wheel input from its child line edit.
    if(qobject_cast<QLineEdit*>(field))field=field->parentWidget();
    if(!field || field->hasFocus() || field->isAncestorOf(QApplication::focusWidget()))
        return false;
    if(!qobject_cast<QAbstractSpinBox*>(field) && !qobject_cast<QComboBox*>(field)
            && !qobject_cast<QSlider*>(field))return false;
    for(auto *parent=field->parentWidget();parent;parent=parent->parentWidget()){
        auto *area=qobject_cast<QScrollArea*>(parent);
        if(!area)continue;
        if(!area->verticalScrollBar()->maximum() && !area->horizontalScrollBar()->maximum())
            return false;
        auto *view=area->viewport();
        QWheelEvent scroll(view->mapFromGlobal(wheel->globalPosition()),wheel->globalPosition(),
            wheel->pixelDelta(),wheel->angleDelta(),wheel->buttons(),wheel->modifiers(),
            wheel->phase(),wheel->inverted(),wheel->source(),wheel->pointingDevice());
        QCoreApplication::sendEvent(view,&scroll);
        wheel->accept();
        return true;
    }
    return false;
}

// Keep the active field visible after tab navigation or a direct focus change.
inline QScrollArea *formScroll(QWidget *panel) {
    // Native wheel events can give a WheelFocus field focus *before*
    // its event filter runs. Require click or Tab to start editing.
    for(auto *field:panel->findChildren<QWidget*>()){
        if(field->focusPolicy()==Qt::WheelFocus &&
           (qobject_cast<QAbstractSpinBox*>(field) || qobject_cast<QSlider*>(field) ||
            qobject_cast<QComboBox*>(field)))field->setFocusPolicy(Qt::StrongFocus);
    }
    auto *area=scroll(panel);
    QObject::connect(qApp,&QApplication::focusChanged,area,[area,panel](QWidget *,QWidget *next){
        if(!next || !area->isVisible() || !panel->isAncestorOf(next))return;
        const QRect field(next->mapTo(area->viewport(),QPoint()),next->size());
        if(area->viewport()->rect().contains(field))return;
        // Line edits otherwise scroll to the caret, which can clip the field.
        const auto center=next->mapTo(panel,next->rect().center());
        area->ensureVisible(center.x(),center.y(),field.width()/2+4,field.height()/2+4);
    });
    return area;
}
template<class Button=QPushButton>
inline Button *push(const QString &name) {
    auto *b=new Button(name);
    const std::pair<QStringList,QStyle::StandardPixmap> icons[]={
        {{"inicio"},QStyle::SP_DirHomeIcon},
        {{"abrir","importar","cargar"},QStyle::SP_DialogOpenButton},
        {{"guardar","exportar"},QStyle::SP_DialogSaveButton},
        {{"recargar","actualizar"},QStyle::SP_BrowserReload},
        {{"carpeta","directorio"},QStyle::SP_DirOpenIcon},
        {{"crear","nueva","nuevo","generar"},QStyle::SP_FileDialogNewFolder},
        {{"aplicar","validar","usar","asignar","revelar"},QStyle::SP_DialogApplyButton},
        {{"limpiar","quitar","eliminar"},QStyle::SP_TrashIcon},
        {{"cerrar","salir"},QStyle::SP_DialogCloseButton}
    };
    for (auto &entry:icons) {
        if (std::any_of(entry.first.begin(),entry.first.end(),[&](const QString &s){
            return name.contains(s,Qt::CaseInsensitive);
        })) {
            b->setIcon(b->style()->standardIcon(entry.second));
            b->setIconSize({16,16});
            break;
        }
    }
    b->setToolTip(name);
    b->setStatusTip(name);
    b->setAccessibleName(name);
    b->setCursor(Qt::PointingHandCursor);
    b->setMinimumHeight(28);
    return b;
}

enum class PathAction { Directory, OpenFile, SaveFile };
inline QPushButton *pathRow(QGridLayout *grid,int row,const QString &title,QLineEdit *edit,PathAction action=PathAction::Directory) {
    auto *label=new QLabel(title);
    label->setAlignment(Qt::AlignRight|Qt::AlignVCenter);
    grid->addWidget(label,row,0);
    edit->setClearButtonEnabled(true);
    edit->setToolTip(title);
    grid->addWidget(edit,row,1);
    edit->setStatusTip(title);
    const bool folder=action==PathAction::Directory, output=action==PathAction::SaveFile;
    if(edit->placeholderText().isEmpty())
        edit->setPlaceholderText(folder?"Selecciona un directorio":output?"Ruta de salida":"Selecciona un archivo");
    auto *b=push(folder?"Abrir carpeta":output?"Guardar archivo":"Abrir archivo");
    const QString tip=folder?"Seleccionar directorio":output?"Elegir ruta de salida":"Seleccionar archivo";
    b->setToolTip(tip);
    b->setStatusTip(tip);
    b->setAccessibleName(tip);
    b->setText("");
    b->setFixedWidth(40);
    grid->addWidget(b,row,2);
    return b;
}
inline void unavailable(QWidget *control, const QString &message="Función pendiente en esta versión.") {
    control->setEnabled(false);
    control->setAccessibleDescription(message);
    control->setToolTip(message);
    control->setStatusTip(message);
}
inline void palette(QApplication &app) {
    app.setStyle("Fusion");
    QPalette p;
    const std::pair<QPalette::ColorRole,const char*> colors[]={
        {QPalette::Window,"#1f1f1f"},{QPalette::WindowText,"#e6e6e6"},
        {QPalette::Base,"#262626"},{QPalette::AlternateBase,"#232323"},
        {QPalette::ToolTipBase,"#202020"},{QPalette::ToolTipText,"#f7f7f7"},
        {QPalette::Text,"#f0f0f0"},{QPalette::Button,"#303030"},
        {QPalette::ButtonText,"#f7f7f7"},{QPalette::BrightText,"#f87171"},
        {QPalette::Highlight,"#4a4a4a"},{QPalette::HighlightedText,"#ffffff"},
        {QPalette::Link,"#9a9a9a"}
    };
    for (auto &color:colors) p.setColor(color.first,QColor(color.second));
    for (auto role:{QPalette::Text,QPalette::ButtonText,QPalette::WindowText})
        p.setColor(QPalette::Disabled,role,QColor("#7a7a7a"));
    app.setPalette(p);
}

struct Progress {
    QLabel *status=note("Listo","color:#f0f0f0; font-weight:600;");
    QLabel *time=new QLabel("Tiempo: --");
    QLabel *phase=note("Sin operación en curso");
    QProgressBar *bar=new QProgressBar;
    QProgressBar *spinner=new QProgressBar;
    QLabel *last=new QLabel("Ultimo ajuste: -- ms");
    QElapsedTimer watch;
    QElapsedTimer preview;
    QWidget *build(QStatusBar *bottom) {
        auto *panel=new QWidget;
        panel->setObjectName("globalProgressPanel");
        panel->setStyleSheet("QWidget#globalProgressPanel {background-color:#262626; border:1px solid #505050; border-radius:4px;}");
        auto *col=column(panel,0,3);
        col->setContentsMargins(8,5,8,5);
        auto *top=new QHBoxLayout;
        top->setSpacing(8);
        time->setAlignment(Qt::AlignRight|Qt::AlignVCenter);
        time->setStyleSheet("font-size:11px; color:#d4d4d4;");
        phase->setStyleSheet("font-size:11px; color:#a6a6a6;");
        top->addWidget(status,2);
        top->addWidget(time,1);
        col->addLayout(top);
        for(auto *p:{bar,spinner}){
            p->setRange(0,1);
            p->setValue(0);
            p->setTextVisible(false);
        }
        bar->setMaximumHeight(8);
        col->addWidget(bar);
        col->addWidget(phase);
        spinner->setFixedWidth(84);
        spinner->setMaximumHeight(9);
        last->setStyleSheet("color:#d4d4d4;");
        bottom->addPermanentWidget(spinner);
        bottom->addPermanentWidget(last);
        return panel;
    }
    // preview_load.py only exposes a load expected to take a second or
    // longer, or one which actually crosses the one-second threshold.
    QElapsedTimer load,completed;
    double estimate=0.;
    bool loadVisible=false;
    static QString duration(double seconds) {
        if(seconds<60.)return QString::number(seconds,'f',1)+"s";
        const int minutes=int(seconds/60.);
        return QString("%1m %2s").arg(minutes).arg(int(std::nearbyint(seconds-minutes*60)),2,10,QChar('0'));
    }
    void startLoad(const QString &file,double expected) {
        completed.invalidate();
        idle();
        load.start();
        loadVisible=false;
        estimate=expected;
        updateLoad(file,0.);
    }
    void updateLoad(const QString &file,double elapsed) {
        if(!loadVisible && estimate<1. && elapsed<1.)return;
        loadVisible=true;
        status->setText("Vista previa: cargando "+file);
        time->setText(QString("Transcurrido %1 | estimado ~%2 | restante %3")
            .arg(duration(elapsed),duration(estimate),duration(std::max(0.,estimate-elapsed))));
        phase->setText("RAW/archivo: activo | Vista previa: pendiente | Caché: pendiente");
        bar->setRange(0,100);
        bar->setValue(elapsed>estimate?95:int((elapsed/estimate)*90.));
    }
    void finishLoad(const QString &file,bool success,double elapsed,bool cached=false) {
        load.invalidate();
        if(cached || !loadVisible){idle();return;}
        status->setText((success?QString("Vista previa cargada: "):QString("Error de vista previa: "))+file);
        time->setText("Total: "+duration(elapsed));
        phase->setText(success?"RAW/archivo: listo | Vista previa: lista | Caché: actualizada":
                              "RAW/archivo: error | Vista previa: detenida | Caché: sin actualizar");
        bar->setRange(0,100);
        bar->setValue(success?100:0);
        completed.start();
    }
    void finishTask() {
        watch.invalidate();
        status->setText("Completado: OK");
        time->setText("Finalizado");
        phase->setText("Sin tareas en ejecución");
        bar->setRange(0,1);
        bar->setValue(1);
        completed.start();
    }
    bool showingResult() const {return completed.isValid() && completed.elapsed()<1800;}
    void activity(const QString &title,const QString &description) {
        completed.invalidate();
        if (!watch.isValid()) watch.start();
        status->setText(title);
        phase->setText(description);
        bar->setRange(0,0);
        time->setText(QString("Tiempo: %1 s").arg(watch.elapsed()/1000));
    }
    void idle() {
        completed.invalidate();
        watch.invalidate();
        status->setText("Listo");
        phase->setText("Sin operación en curso");
        time->setText("Tiempo: --");
        bar->setRange(0,1);
        bar->setValue(0);
    }
    void rendering(bool start) {
        if(start) {preview.start();spinner->setRange(0,0);}
        else {
            if(preview.isValid()) last->setText(QString("Ultimo ajuste: %1 ms").arg(preview.elapsed()));
            preview.invalidate();
            spinner->setRange(0,1);
            spinner->setValue(0);
        }
    }
};

// QScrollArea normally reserves the preferred height. A wrapped label
// spanning several rows can have a much larger hint than its text needs.
// Let the layout use its minimum at the available width, as on a normal tab.
class SessionForm final : public QWidget {
public:
    int heightForWidth(int width) const override {
        return layout() ? layout()->minimumHeightForWidth(width) : -1;
    }
};

struct SessionPage {
    QLineEdit *root=new QLineEdit, *name=new QLineEdit, *light=new QLineEdit, *capture=new QLineEdit;
    QLabel *active=note("Sin sesión activa");
    QComboBox *recent=new QComboBox;
    QLabel *counts[6]{};
    QLabel *updated=note("Sin sesión activa","color:#d4d4d4;");
    QLineEdit *directories[3]{};
    QPushButton *choose=nullptr,*use=push("Usar carpeta actual"),*create=push("Crear sesión");
    QPushButton *open=push("Abrir sesión"),*save=push("Guardar sesión");
    QPushButton *openRecent=push("Abrir reciente"),*list=push("Actualizar lista"),*stats=push("Actualizar estadísticas");
    QWidget *build() {
        auto *page=new SessionForm;
        auto *outer=column(page,8,8);
        auto *box=new QGroupBox("Gestión de sesión");
        auto *grid=new QGridLayout(box);
        root->setPlaceholderText("Directorio raiz del proyecto");
        choose=pathRow(grid,0,"Directorio raíz de sesión",root);
        choose->setToolTip("Seleccionar directorio");
        const char *titles[]={"Nombre de sesión","Condiciones de iluminación","Notas de toma"};
        name->setPlaceholderText("Nombre visible de la sesion");
        light->setPlaceholderText("Iluminante, entorno y estabilidad de la luz");
        capture->setPlaceholderText("Camara, optica, carta, distancia o incidencias");
        int row=1;
        for (auto *field:{name,light,capture}) {
            auto *label=new QLabel(titles[row-1]);
            label->setBuddy(field);
            grid->addWidget(label,row,0);
            grid->addWidget(field,row++,1,1,2);
        }
        auto *buttons=new QHBoxLayout;
        for(auto *b:{use,create,open,save}) buttons->addWidget(b);
        grid->addLayout(buttons,4,0,1,3);
        grid->addWidget(active,5,0,1,3);
        outer->addWidget(box);

        auto *history=new QGroupBox("Sesiones recientes");
        auto *options=new QGridLayout(history);
        recent->setMinimumContentsLength(32);
        options->addWidget(recent,0,0,1,2);
        options->addWidget(openRecent,0,2);
        options->addWidget(list,1,0,1,3);
        outer->addWidget(history);

        auto *summary=new QGroupBox("Resumen de sesión");
        auto *table=new QGridLayout(summary);
        const char *metrics[]={"Imágenes RAW","Imágenes TIFF","Perfiles ICC","Perfiles de ajuste","Mochilas RAW","Elementos en cola"};
        for(int i=0;i<6;++i){
            counts[i]=new QLabel("0");
            counts[i]->setAlignment(Qt::AlignRight|Qt::AlignVCenter);
            counts[i]->setStyleSheet("font-weight:600; color:#f0f0f0;");
            table->addWidget(new QLabel(metrics[i]),i,0);
            table->addWidget(counts[i],i,1);
        }
        table->addWidget(updated,0,2,3,1);
        table->addWidget(stats,3,2);
        table->setColumnStretch(2,1);
        outer->addWidget(summary);
        auto *project=new QGroupBox("Estructura persistente del proyecto");
        auto *paths=new QGridLayout(project);
        const char *names[]={"00_configuraciones","01_ORG originales RAW","02_DRV derivados"};
        for(int i=0;i<3;++i){
            directories[i]=new QLineEdit;
            directories[i]->setReadOnly(true);
            paths->addWidget(new QLabel(names[i]),i,0);
            paths->addWidget(directories[i],i,1);
        }
        outer->addWidget(project);
        outer->addStretch();
        return page;
    }
    void paths(const QJsonObject &dirs) {
        QStringList keys{"config","raw","exports"};
        QStringList suffix{"00_configuraciones","01_ORG","02_DRV"};
        const auto path=QDir::fromNativeSeparators(root->text().trimmed());
        for(int i=0;i<3;++i){
            QString value=dirs[keys[i]].toString(QDir(path).filePath(suffix[i]));
            directories[i]->setText(path.isEmpty()?QString():QDir::toNativeSeparators(value));
        }
    }
};

// Paths must keep the identifying filename visible even when every image
// shares a long session prefix. Keep the full value for actions and copying.
class QueuePathDelegate final : public QStyledItemDelegate {
public:
    using QStyledItemDelegate::QStyledItemDelegate;
protected:
    void initStyleOption(QStyleOptionViewItem *option,const QModelIndex &index) const override {
        QStyledItemDelegate::initStyleOption(option,index);
        option->features.setFlag(QStyleOptionViewItem::WrapText,false);
        option->textElideMode=Qt::ElideLeft;
    }
};

struct QueuePage {
    QTableWidget *table=new QTableWidget(0,6), *tasks=new QTableWidget(0,4);
    QPushButton *add=push("Añadir selección"), *raw=push("Añadir RAW de sesión"), *assign=push("Asignar perfil activo");
    QPushButton *remove=push("Quitar seleccionados"), *clear=push("Limpiar cola"), *process=push("Revelar cola");
    QLabel *status=note("Elementos: 0 | Pendientes: 0 | OK: 0 | Error: 0");
    QLabel *activity=new QLabel("Sin tareas en ejecución");
    QProgressBar *progress=new QProgressBar;
    QPlainTextEdit *log=new QPlainTextEdit;
    QWidget *build() {
        auto *page=new QWidget;
        auto *outer=column(page,8,8);
        auto *box=new QGroupBox("Cola de imágenes para revelado");
        auto *col=new QVBoxLayout(box);
        auto *actions=new QHBoxLayout;
        for (auto *b:{add,raw,assign,remove,clear,process}) actions->addWidget(b);
        col->addLayout(actions);
        col->addWidget(status);
        table->setHorizontalHeaderLabels({"Archivo","Perfil","Estado","Progreso","TIFF salida","Mensaje"});
        for(int i:{0,4,5}) table->horizontalHeader()->setSectionResizeMode(i,QHeaderView::Stretch);
        for(int i:{1,3}) table->horizontalHeader()->setSectionResizeMode(i,QHeaderView::ResizeToContents);
        for(int i:{0,4})table->setItemDelegateForColumn(i,new QueuePathDelegate(table));
        table->setAccessibleName("Cola de revelado de la sesión");
        for(auto *view:{table,tasks}) {
            view->setSelectionBehavior(QAbstractItemView::SelectRows);
            view->setEditTriggers(QAbstractItemView::NoEditTriggers);
        }
        col->addWidget(table,1);
        outer->addWidget(box,2);

        auto *monitor=new QGroupBox("Monitoreo de ejecución");
        auto *list=new QVBoxLayout(monitor);
        auto *top=new QHBoxLayout;
        top->addWidget(activity,1);
        progress->setRange(0,1);
        progress->setValue(0);
        top->addWidget(progress,1);
        list->addLayout(top);
        tasks->setHorizontalHeaderLabels({"ID","Tarea","Estado","Detalle"});
        for(int i:{1,3}) tasks->horizontalHeader()->setSectionResizeMode(i,QHeaderView::Stretch);
        list->addWidget(tasks,1);
        log->setReadOnly(true);
        log->setMaximumBlockCount(2000);
        log->setPlaceholderText("Eventos y trazas de flujo");
        list->addWidget(log,1);
        outer->addWidget(monitor,2);
        return page;
    }
    void populate(const QJsonArray &items,const QJsonArray &profiles) {
        int done=0, errors=0;
        table->setRowCount(0);
        table->setRowCount(items.size());
        for(int row=0;row<items.size();++row) {
            auto entry=items[row].toObject();
            auto state=entry["status"].toString();
            done+=state=="done";
            errors+=state=="error";
            const auto id=entry["development_profile_id"].toString();
            if(id.isEmpty())entry["development_profile_id"]="Actual";
            for (const auto &profile:profiles)
                if (!id.isEmpty() && profile.toObject()["id"].toString()==id)
                    entry["development_profile_id"]=profile.toObject()["name"].toString().isEmpty()?id:profile.toObject()["name"].toString();
            int col=0;
            for (auto *key:{"source","development_profile_id","status","output_tiff","message"}) {
                auto *cell=new QTableWidgetItem(entry[key].toString());
                cell->setToolTip(cell->text());
                if (col==3) ++col;
                table->setItem(row,col++,cell);
            }
            table->setCellWidget(row,3,indicator(state,entry["progress"].toInt()));
        }
        status->setText(QString("Elementos: %1 | Pendientes: %2 | OK: %3 | Error: %4")
                        .arg(items.size()).arg(items.size()-done-errors).arg(done).arg(errors));
    }
    static QProgressBar *indicator(const QString &state,int percent) {
        auto *bar=new QProgressBar;
        bar->setMinimumWidth(150);
        bar->setMaximumHeight(18);
        bar->setRange(0,100);
        bar->setValue(state=="done"?100:std::clamp(percent,0,100));
        if(state=="error")bar->setFormat("Error");
        else if(state=="queued")bar->setFormat("En cola");
        else bar->setFormat(QString::number(bar->value())+"%");
        QString color;
        if(state=="done")color="#047857";
        if(state=="error")color="#b91c1c";
        if(state=="queued"||state=="processing")color="#4a4a4a";
        if(!color.isEmpty())bar->setStyleSheet("QProgressBar::chunk { background-color: "+color+"; } QProgressBar { text-align: center; }");
        return bar;
    }

    // Queue and direct batches create persistent task records here. Transient
    // foreground activity may finish without erasing any previous records.
    int transient=-1,active=-1;
    QHash<QString,int> percentages;
    QString label="Procesar cola de revelado";
    void begin(Progress &panel,const QString &title="Procesar cola de revelado"){
        label=title;
        track({},{});
        active=tasks->rowCount();
        tasks->insertRow(active);
        for(int i=0;i<4;++i)tasks->setItem(active,i,new QTableWidgetItem);
        tasks->item(active,0)->setText(QString::number(active+1));
        tasks->item(active,1)->setText(label);
        tasks->item(active,2)->setText("En curso");
        tasks->scrollToBottom();
        percentages.clear();
        progress->resetFormat();
        activity->setText("Ejecutando: "+label);
        progress->setRange(0,0);
        panel.completed.invalidate();
        panel.watch.start();
        panel.status->setText(activity->text());
        panel.phase->setText("1 tarea activa | Tarea en segundo plano");
        panel.bar->setRange(0,0);
        panel.time->setText("Transcurrido 0.0s");
    }
    void elapsed(Progress &panel) const {
        if(active<0 || !panel.watch.isValid())return;
        const QString elapsed=Progress::duration(panel.watch.nsecsElapsed()*1.e-9);
        auto text=QString("Transcurrido ")+elapsed;
        if(progress->maximum())text=QString("Avance: %1% | ").arg(progress->value())+text;
        panel.time->setText(text);
    }
    void updateProgress(Progress &panel,const QString &source,int percent,const QString &message){
        percentages[source]=percent;
        int sum=0;
        for(int value:percentages)sum+=value;
        const int average=int(std::nearbyint(double(sum)/double(percentages.size())));
        for(auto *bar:{progress,panel.bar}) {
            bar->setRange(0,100);
            bar->setValue(average);
        }
        panel.phase->setText("1 tarea activa | "+message+
            (message.contains(source)?QString():": "+source));
        elapsed(panel);
    }
    void advance(Progress &panel,int row,const QString &state,int percent,
                 const QString &message,const QString &output={}){
        const QString source=table->item(row,0)->text();
        updateProgress(panel,source,percent,message);
        table->setItem(row,2,new QTableWidgetItem(state));
        table->setCellWidget(row,3,indicator(state,percent));
        auto *path=new QTableWidgetItem(output);
        path->setToolTip(output);
        table->setItem(row,4,path);
        auto *note=new QTableWidgetItem(message);
        note->setToolTip(message);
        table->setItem(row,5,note);
    }
    void finish(Progress &panel,const QString &result,const QString &detail){
        if(active<0)return;
        tasks->item(active,2)->setText(result);
        tasks->item(active,3)->setText(detail);
        tasks->item(active,3)->setToolTip(detail);
        tasks->scrollToBottom();
        active=-1;
        activity->setText("Sin tareas en ejecucion");
        progress->setRange(0,1);
        progress->setValue(result=="Completado"?1:0);
        if(result!="Completado")progress->setFormat(result);
        panel.finishTask();
        QTimer::singleShot(1800,activity,[this,&panel]{
            if(active<0 && panel.completed.isValid() && panel.time->text()=="Finalizado")panel.idle();
        });
        panel.status->setText(result+": "+detail);
        panel.bar->setValue(progress->value());
    }
    void track(const QString &title,const QString &detail) {
        if(active>=0)return;
        if(!title.isEmpty()) {
            if(transient<0){
                transient=tasks->rowCount();
                tasks->insertRow(transient);
                for(int i=0;i<4;++i) tasks->setItem(transient,i,new QTableWidgetItem);
                tasks->item(transient,0)->setText(QString::number(transient+1));
                progress->setRange(0,0);
            }
            tasks->item(transient,1)->setText(title);
            tasks->item(transient,2)->setText("En curso");
            tasks->item(transient,3)->setText(detail);
            activity->setText(title);
        } else if(transient>=0) {
            tasks->removeRow(transient);
            transient=-1;
            progress->setRange(0,1);
            const int last=tasks->rowCount()-1;
            progress->setValue(last>=0 && tasks->item(last,2)->text()=="Completado"?1:0);
            activity->setText(last<0?"Sin tareas en ejecución":"Sin tareas en ejecucion");
        }
    }
};
} // namespace probraw::ui

