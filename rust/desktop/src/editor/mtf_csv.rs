use probraw_mtf::csv as render;

#[test]
fn python_csv_bytes() {
    let input = include_str!("../../../plataformas/mtf.json");
    let csv = render(&serde_json::from_str(input).unwrap());
    let expected = include_str!("../../../plataformas/mtf.expected.json");
    let text: String = serde_json::from_str(expected).unwrap();
    assert_eq!(csv, text);
    assert!(!csv.contains("\r\r\n"));
}
