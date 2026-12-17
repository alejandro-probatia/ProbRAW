use roi_rs::port::geometry;

#[test]
fn halves_round_to_even() {
    let r = geometry(5, 3, 7, 9, 16, 16, 8, 8, 2).unwrap();
    assert_eq!(r, [2, 2, 4, 4, 0, 0, 8, 8, 2, 2, 4, 4]);
}

#[test]
fn preserve_one_pixel_at_the_border() {
    assert_eq!(
        geometry(-10, 40, 4, -3, 0, 0, 5, 5, -2).unwrap(),
        [0, 4, 1, 1, 0, 4, 1, 1, 0, 0, 1, 1]
    );
    assert!(geometry(0, 0, 3, 4, 0, 0, 0, 5, 0).is_err());
    assert!(geometry(0, 0, 3, 4, 0, 0, 5, 5, i64::MIN).is_err());
}
