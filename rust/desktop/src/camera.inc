    static QString canonicalIcc(const QString &name){
        if(name.isEmpty())return {};
        return QDir::cleanPath(QDir::fromNativeSeparators(name));
    }
    int cameraIndex(const QString &file) const {
        if(file.isEmpty())return 0;
        const auto key=canonicalIcc(file);
        for(int i=1;i<iccFiles->count();++i)
            if(iccFiles->itemData(i).toString().compare(key,Qt::CaseSensitive)==0)return i;
#ifdef Q_OS_WIN
        for(int i=1;i<iccFiles->count();++i)
            if(iccFiles->itemData(i).toString().compare(key,Qt::CaseInsensitive)==0)return i;
#endif
        return -1;
    }
    int includeIcc(const QString &path){
        const int row=cameraIndex(path);
        if(row>=0)return row;
        iccFiles->addItem(QFileInfo(path).completeBaseName(),canonicalIcc(path));
        return iccFiles->count()-1;
    }
    static QString cameraLabel(const QJsonObject &item){
        static const QHash<QString,QString> labels{
            {"validated","validado"},{"expired","caducado"},{"rejected","rechazado"},
            {"draft","pendiente QA"},{"not_validated","sin validar"},{"sin_estado","sin estado"},
            {"passed","superado"},{"failed","fallido"},{"loaded","cargado"}
        };
        auto name=item["name"].toString();
        QStringList suffix;
        const auto status=item["status"].toString();
        if(!status.isEmpty()&&status!="unknown")suffix<<labels.value(status,status);
        const auto source=item["source"].toString();
        if(!source.isEmpty()&&source!="generated"&&source!="active")suffix<<labels.value(source,source);
        if(!suffix.isEmpty())name+=" ("+suffix.join(", ")+")";
        return name;
    }
    void cameraChoice(){
        const int count=std::max(0,iccFiles->count()-1);
        const bool active=existing->isChecked();
        space->setEnabled(standard->isChecked());
        iccFiles->setEnabled(active||count);
        iccStatus->setEnabled(active||count);
        iccAvailability->setText(count?QString("Perfiles ICC disponibles en esta sesion: %1. Seleccionar uno lo activa en la imagen actual.").arg(count)
                :"Esta sesion todavia no tiene ICC generados. Usa la opcion Generar perfil ICC o deja ProPhoto RGB por defecto.");
        iccStatus->setText(QString("Perfiles ICC de sesion: %1 | Activo: %2")
            .arg(count).arg(active&&iccFiles->currentIndex()>0?iccFiles->currentText():"ninguno"));
        iccInfo->setText(iccStatus->text());
        if(!iccDecision)return;
        if(standard->isChecked())iccDecision->setText("Perfil ICC RGB estandar: sRGB, Adobe RGB o ProPhoto RGB. ProPhoto RGB se usa por defecto si no eliges otro perfil.");
        else if(active)iccDecision->setText(count?
                "Perfiles de sesion: selecciona un ICC generado o registrado en esta sesion para activarlo en la imagen."
                :"No hay ICC de sesion todavia. Mientras tanto se usa ProPhoto RGB como perfil ICC RGB estandar.");
        else iccDecision->setText("Generar perfil ICC: selecciona la carta de color y crea un ICC que quedara disponible en los perfiles de la sesion.");
    }
    void cameraInfo(const QJsonObject &state){
        if(current.isEmpty()){
            iccFile->setText("Imagen seleccionada: ninguna\nNo hay imagen activa para comprobar ICC.");
            return;
        }
        const auto filename=QFileInfo(current).fileName();
        QString lines="Imagen seleccionada: "+filename+"\n";
        if(!QDir::match(rawFilters,filename))
            lines+="No es un RAW gestionado con mochila ProbRAW; no hay ICC de entrada asignable.";
        else if(!editor.saved_photo())
            lines+="Sin mochila ProbRAW. Esta imagen todavia no tiene perfil ICC asignado.";
        else{
            const auto color=state["color_management"].toObject();
            const auto camera=state["camera"].toObject();
            auto stored=canonicalIcc(color["icc_profile_path"].toString());
            if(!stored.isEmpty()&&QDir::isRelativePath(stored))
                stored=QDir(state["root"].toString()).filePath(stored);
            auto name=camera["name"].toString();
            if(name.isEmpty())name=camera["id"].toString();
            if(name.isEmpty()&&!stored.isEmpty()){
                const int idx=cameraIndex(stored);
                name=idx>0?iccFiles->itemText(idx):QFileInfo(stored).fileName();
            }
            if(name.isEmpty())lines+="Sin perfil ICC aplicado a esta imagen.";
            else{
                lines+="ICC aplicado: "+name;
                if(!stored.isEmpty())lines+="\nArchivo ICC: "+QDir::toNativeSeparators(stored);
                const auto role=color["icc_profile_role"].toString();
                if(!role.isEmpty())lines+="\nRol: "+role;
            }
        }
        iccFile->setText(lines);
    }
    void loadProfiles(const QString &path) {
        const auto old=iccFiles->currentData().toString();
        QSignalBlocker guard(iccFiles);
        iccFiles->clear();
        iccFiles->addItem("Sin perfil ICC elegido",QString());
        if(!path.isEmpty()){
            const auto entries=QJsonDocument::fromJson(text(editor.camera_profiles()).toUtf8()).array();
            for(auto entry:entries){
                auto item=entry.toObject();
                iccFiles->addItem(cameraLabel(item),canonicalIcc(item["path"].toString()));
            }
        }
        iccFiles->setCurrentIndex(std::max(0,cameraIndex(old)));
        cameraChoice();
    }
