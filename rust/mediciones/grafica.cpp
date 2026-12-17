// Offscreen test of the very same widget header used in the desktop executable.
#include "../desktop/src/mtf_plot.h"

int main(int argc,char **argv){
    qputenv("QT_QPA_PLATFORM","offscreen");
    QApplication app(argc,argv);
    if(app.arguments().size()!=3||app.platformName()!="offscreen")return 2;
    QDir dir(app.arguments().at(2));
    QFile src(app.arguments().at(1));
    if(!src.open(QIODevice::ReadOnly))return 3;
    auto series=QJsonDocument::fromJson(src.readAll()).object();
    if(series.isEmpty())return 4;
    for(const auto size:{QSize(497,260),QSize(944,560)}){
        for(const auto &title:QStringList{"ESF","LSF","MTF","CA lateral"}){
            probraw::ui::EdgePlot plot(title);
            plot.resize(size);
            auto save=[&](QString tag){
                auto path=dir.filePath(title.left(2)+QString::number(size.width())+"-"+tag+"-rust.png");
                if(!plot.grab().save(path))throw std::runtime_error("PNG");
            };
            plot.setSeries({});
            save("empty");
            plot.setSeries(series);
            save("data");
            QPointF point(size.width()*0.76,size.height()*0.51);
            QMouseEvent motion(QEvent::MouseMove,point,point,Qt::NoButton,Qt::NoButton,Qt::NoModifier);
            QApplication::sendEvent(&plot,&motion);
            save("hover");
            plot.setSeries({});
            save("clear");
        }
    }
    return 0;
}
