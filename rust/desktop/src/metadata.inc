// The four trees and full JSON view mirror the project's metadata panel.
// Keep display formatting in Rust and use the original report for inspection.
    QWidget *metadataPage = new QWidget;
    QLabel *metadataFile = new QLabel;
    QTabWidget *metadataTabs = new QTabWidget;
    QPlainTextEdit *metadataAll = new QPlainTextEdit;
    std::array<QTreeWidget*,4> trees{};
    QPushButton *showAll = nullptr;
    int metadataPending = -1;
    QString metadataPayload;

    void clearMetadata(const QString &message={}) {
        metadataPending=-1;
        metadataPayload.clear();
        metadataAll->clear();
        for(auto *tree:trees) tree->clear();
        if(!message.isEmpty()) trees[0]->addTopLevelItem(new QTreeWidgetItem(QStringList{message,""}));
        metadataFile->setText(current.isEmpty() ? QString("Sin archivo seleccionado") : "Metadatos: "+current);
    }

    void readMetadata(bool full) {
        if(!loaded || current.isEmpty() || !pending.isEmpty()) return;
        if(inspecting>=0) {
            if(inspecting==5 && current==inspectedImage) return;
            metadataPending=std::max(metadataPending,full?5:0);
            return;
        }
        clearMetadata("Leyendo metadatos...");
        inspect(full?5:0);
    }

    void revealMetadata() {
        tabs->setCurrentIndex(1);
        const auto widths=split->sizes();
        if(widths[0]<64) split->setSizes({300,std::max(420,split->width()-300-widths[2]),widths[2]});
        {
            QSignalBlocker blocker(left);
            left->setCurrentWidget(metadataPage);
        }
        readMetadata(true);
    }

    void buildMetadata() {
        auto *box=new QVBoxLayout(metadataPage);
        box->setContentsMargins(4,4,4,4);
        box->setSpacing(6);
        metadataFile->setTextFormat(Qt::PlainText);
        metadataFile->setWordWrap(true);
        metadataFile->setStyleSheet("font-size: 12px; color: #d8d8d8;");
        box->addWidget(metadataFile);
        auto *actions=new QHBoxLayout;
        metadata=button("Leer metadatos",[this]{readMetadata(true);});
        metadata->setEnabled(false);
        showAll=button("JSON completo",[this]{metadataTabs->setCurrentWidget(metadataAll);});
        actions->addWidget(metadata);
        actions->addWidget(showAll);
        box->addLayout(actions);
        const QStringList labels={"Resumen","EXIF","GPS","C2PA"};
        for(int i=0;i<labels.size();++i){
            auto *tree=trees[i]=new QTreeWidget;
            tree->setHeaderLabels({"Campo","Valor"});
            tree->header()->setSectionResizeMode(0,QHeaderView::ResizeToContents);
            tree->header()->setSectionResizeMode(1,QHeaderView::Stretch);
            tree->setAlternatingRowColors(true);
            tree->setRootIsDecorated(true);
            tree->setUniformRowHeights(false);
            tree->setTextElideMode(Qt::ElideMiddle);
            metadataTabs->addTab(tree,labels[i]);
        }
        metadataAll->setReadOnly(true);
        metadataAll->setPlaceholderText("JSON completo");
        metadataAll->setLineWrapMode(QPlainTextEdit::NoWrap);
        metadataTabs->addTab(metadataAll,"Todo");
        box->addWidget(metadataTabs,1);
        clearMetadata();
        left->addTab(metadataPage,"Metadatos");
        connect(left,&QTabWidget::currentChanged,this,[this]{
            if(left->currentWidget()==metadataPage && metadataPayload.isEmpty()) readMetadata(false);
        });
    }

    void fillMetadata(const QString &payload) {
        const auto display=QJsonDocument::fromJson(text(metadata_display(bytes(payload))).toUtf8()).object();
        const QStringList keys={"summary","exif","gps","c2pa"};
        for(int i=0;i<keys.size();++i) {
            auto *tree=trees[i];
            tree->clear();
            const auto groups=display.value(keys[i]).toArray();
            if(groups.isEmpty()) tree->addTopLevelItem(new QTreeWidgetItem(QStringList{"Sin datos",""}));
            for(const auto &g:groups) {
                const auto obj=g.toObject();
                auto *parent=new QTreeWidgetItem(tree,{obj["title"].toString(),""});
                auto font=parent->font(0);
                font.setBold(true);
                parent->setFont(0,font);
                for(const auto &entry:obj["items"].toArray()){
                    const auto pair=entry.toObject();
                    const QString value=pair["value"].toString();
                    auto *child=new QTreeWidgetItem(parent,{pair["label"].toString(),value});
                    child->setToolTip(1,Qt::convertFromPlainText(value));
                }
            }
            tree->expandToDepth(0);
        }
        metadataAll->setPlainText(display["all"].toString());
        // Preserve the plain-text widget's LF convention in inspection
        // captures. The original CLI bytes are checked separately.
        metadataPayload=payload;
        metadataPayload.replace("\r\n","\n");
    }
