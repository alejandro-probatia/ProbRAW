    activate(root.absolutePath(),false);
    tabs->setCurrentIndex(2);
    snapshot("inicio");
    run("procesar");
    for(int i=0;i<28 && progress.showingResult();++i)settle();
    snapshot("reposo");
    activate(root.absolutePath(),false);
    tabs->setCurrentIndex(2);
    snapshot("volver");
    disconnect(changed);
    answer.stop();
    QFile out(dir.filePath("rust.json"));
    require(out.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Informe repetido");
    out.write(QJsonDocument(states).toJson());
    return;
}
