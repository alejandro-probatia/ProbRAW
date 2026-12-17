// Draw at the source dimensions, then let QIcon select a size for the actual
// button and screen. A pre-scaled bitmap gets filtered again in narrow layouts.
namespace viewer_icons {
inline void label(QPainter &p, const QRectF &rect, const QString &text, int points) {
    auto font = QFontDatabase::systemFont(QFontDatabase::GeneralFont);
    font.setBold(true);
    font.setPointSize(points);
    p.setFont(font);
    p.setPen(QColor(points == 13 ? "#f7f7f7" : "#f0f0f0"));
    p.drawText(rect, Qt::AlignCenter, text);
}
inline void scaleBadge(QPainter &p, const QRectF &rect, int points) {
    p.setPen(QPen(QColor("#9a9a9a"), 1.));
    p.setBrush(QColor("#3a3a3a"));
    p.drawRoundedRect(rect, 2., 2.);
    label(p, rect, "1:1", points);
}
inline void arrowhead(QPainter &p, QPointF end, QPointF tangent, double back, double spread) {
    const auto base = end - tangent * back;
    const auto normal = QPointF(-tangent.y(), tangent.x()) * spread;
    p.drawPolygon(QPolygonF{end, base - normal, base + normal});
}
inline void sides(QPainter &p, bool focused) {
    p.setPen(QPen(QColor("#b3b3b3"), 1.1));
    p.setBrush(QColor("#303030"));
    for (int x : {4, 29}) p.drawRoundedRect(QRectF(x, 6, 7, 20), 1.6, 1.6);
    p.setBrush(QColor(focused ? "#3a3a3a" : "#343434"));
    p.drawRoundedRect(QRectF(13, 5, 14, 22), 2., 2.);
    p.setPen(QPen(QColor("#f7f7f7"), 1.8, Qt::SolidLine, Qt::RoundCap));
    p.setBrush(QColor("#f7f7f7"));
    for (int sign : {1, -1}) {
        QPointF start(20 - sign * (focused ? 3 : 12), 16);
        QPointF end(20 - sign * (focused ? 11 : 3), 16);
        p.drawLine(start, end);
        arrowhead(p, end, QPointF(focused ? -sign : sign, 0), 4., 2.8);
    }
}
inline void rotation(QPainter &p, bool clockwise) {
    const QRectF rect(7, 7, 18, 18);
    const double start = clockwise ? 140 : 40;
    const double span = clockwise ? -285 : 285;
    QPainterPath arc;
    arc.arcMoveTo(rect, start);
    arc.arcTo(rect, start, span);
    p.setPen(QPen(QColor("#f7f7f7"), 2.2, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
    p.setBrush(Qt::NoBrush);
    p.drawPath(arc);
    const double angle = qDegreesToRadians(start + span);
    const double x = std::cos(angle), y = std::sin(angle);
    p.setBrush(QColor("#f7f7f7"));
    p.setPen(Qt::NoPen);
    arrowhead(p, rect.center() + QPointF(x, -y) * 9.,
              QPointF(y, x) * (clockwise ? 1. : -1.), 5.4, 3.4);
}
inline void lens(QPainter &p, int index) {
    p.setPen(QPen(QColor("#f7f7f7"), 2.));
    p.setBrush(QColor("#303030"));
    p.drawEllipse(QRectF(5, 4, 18, 18));
    const double end = index == 4 ? 27.5 : 28.;
    p.drawLine(QPointF(19.5, 19.5), QPointF(end, end));
    if (index == 4) {
        scaleBadge(p, QRectF(19, 5, 22, 13), 7);
        return;
    }
    p.setPen(QPen(QColor("#f0f0f0"), 2.));
    p.drawLine(QPointF(10.5, 13), QPointF(17.5, 13));
    if (index == 3) p.drawLine(QPointF(14, 9.5), QPointF(14, 16.5));
}
inline void cache(QPainter &p, bool folder) {
    // At 26 x 22 the silhouette must identify the scope without reading a badge.
    p.setPen(QPen(QColor("#f1f1f1"), 2., Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
    if (folder) {
        QPainterPath shape;
        shape.moveTo(3, 26);
        shape.lineTo(3, 6);
        shape.lineTo(14, 6);
        shape.lineTo(18, 10);
        shape.lineTo(29, 10);
        shape.lineTo(29, 26);
        shape.closeSubpath();
        p.setBrush(QColor("#906739"));
        p.drawPath(shape);
        p.setBrush(QColor("#d2a15d"));
        p.drawPolygon(QPolygonF{{3.,26.},{7.,14.},{31.,14.},{27.,26.}});
    } else {
        p.setBrush(QColor("#254556"));
        p.drawRoundedRect(QRectF(3, 6, 25, 20), 2., 2.);
        p.setBrush(QColor("#dcebf6"));
        p.setPen(Qt::NoPen);
        p.drawEllipse(QPointF(10,12),2.6,2.6);
        p.drawPolygon(QPolygonF{{5.,24.},{12.,17.},{15.,20.},{21.,13.},{27.,24.}});
    }
    p.setPen(QPen(QColor("#302515"), 1.8, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
    p.setBrush(QColor("#ffce39"));
    p.drawPolygon(QPolygonF{{32.,2.},{20.,19.},{28.,19.},{25.,30.},{38.,12.},{30.,12.}});
}
inline QIcon icon(int index, bool focused = false) {
    const char *badge = nullptr;
    QSize size(40, 32);
    switch (index) {
        case 0: badge = "A/B"; break;
        case 2: case 3: size.setWidth(36); break;
        case 4: size.setWidth(44); break;
        case 6: case 7: size.setWidth(32); break;
        case 8: badge = "Crop"; break;
        case 9: badge = "Lab"; break;
        case 10: badge = "H"; break;
        case 11: badge = "V"; break;
    }
    QPixmap img(badge ? QSize(56, 36) : size);
    img.fill(Qt::transparent);
    QPainter p(&img);
    p.setRenderHint(QPainter::Antialiasing);
    if (badge) {
        QRectF rect(3, 4, 50, 28);
        p.setPen(QPen(QColor("#b3b3b3"), 1.2));
        p.setBrush(QColor("#303030"));
        p.drawRoundedRect(rect, 4, 4);
        label(p, rect, badge, 13);
    } else if (index == 1) sides(p, focused);
    else if (index >= 2 && index <= 4) lens(p, index);
    else if (index == 6 || index == 7) rotation(p, index == 7);
    else cache(p, index == 13);
    p.end();
    return QIcon(img);
}
} // namespace viewer_icons
