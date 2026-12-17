//! ColourChecker orientation, mirroring _estimate_rotation_colorchecker.
//! The warp is 600 x 400 even when the input photograph is in portrait orientation.

use chart_rs::port::Polygon;
use core_rs::port::Raster;
const WIDTH: usize = 600;
const HEIGHT: usize = 400;

pub(crate) fn orient(
    image: &Raster,
    matrix: [f64; 9],
    grid: bool,
    polygons: &mut [Polygon],
) -> Option<u8> {
    let (mut pixels, w, h) = super::display(image)?;
    let mut channels = vec![[0u8; 2]; WIDTH * HEIGHT];
    // Grid detection stores the forward matrix as f32 after fitting. Its
    // inverse is calculated from the original f64 matrix and cast separately.
    let warp = if grid {
        matrix.map(|x| x as f32 as f64)
    } else {
        matrix
    };
    // SAFETY: display checks the BGR size. OpenCV reads the 3x3 matrix and
    // writes exactly WIDTH*HEIGHT pairs, retaining no references.
    if unsafe {
        super::pr_board_channels(
            pixels.as_mut_ptr(),
            w,
            h,
            warp.as_ptr(),
            channels.as_mut_ptr().cast(),
        )
    } != 1
    {
        return None;
    }
    let turns = estimate(&channels);
    crate::geometry::project_matrix(matrix, polygons, grid, turns)?;
    Some(turns)
}

// Match NumPy's f32 reduction order at the boundary between two scores.
fn sum(data: &[f32]) -> f32 {
    if data.len() > 128 {
        let (a, b) = data.split_at(data.len() / 16 * 8);
        return sum(a) + sum(b);
    }
    let mut partial = [0f32; 8];
    let mut chunks = data.chunks_exact(8);
    for chunk in &mut chunks {
        for (total, x) in partial.iter_mut().zip(chunk) {
            *total += x;
        }
    }
    let [a, b, c, d, e, f, g, h] = partial;
    chunks
        .remainder()
        .iter()
        .fold(((a + b) + (c + d)) + ((e + f) + (g + h)), |s, x| s + x)
}

fn score(channels: &[[u8; 2]], reverse: bool) -> f32 {
    let mut rows = [0f32; 4];
    let mut light = [0f32; 6];
    let mut values = Vec::with_capacity(60 * 60);
    for (r, row) in rows.iter_mut().enumerate() {
        let mut saturation = [0f32; 6];
        for (c, patch) in saturation.iter_mut().enumerate() {
            // The central 60 percent of each 100 x 100 patch is measured.
            let mut mean = |channel: usize| {
                values.clear();
                for y in r * 100 + 20..r * 100 + 80 {
                    for x in c * 100 + 20..c * 100 + 80 {
                        let pixel = y * WIDTH + x;
                        let i = if reverse {
                            channels.len() - 1 - pixel
                        } else {
                            pixel
                        };
                        values.push(f32::from(channels[i][channel]) / 255.);
                    }
                }
                sum(&values) / values.len() as f32
            };
            *patch = mean(0);
            if r == 3 {
                light[c] = mean(1);
            }
        }
        *row = saturation.iter().sum::<f32>() / 6.;
    }
    let rising = light.windows(2).map(|p| (p[1] - p[0]).max(0.)).sum::<f32>();
    (rows.iter().sum::<f32>() / 4. - rows[3]) * 3. - rising
}

fn estimate(channels: &[[u8; 2]]) -> u8 {
    // Python rotates a portrait candidate once more to score a horizontal
    // grid. Candidates 0 and 3 therefore coincide, as do 1 and 2. A strict
    // comparison preserves the first winning index used for the inverse.
    u8::from(score(channels, true) > score(channels, false))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn neutral_strip_and_ties_use_the_first_best_orientation() {
        let mut board = vec![[120, 128]; WIDTH * HEIGHT];
        assert_eq!(estimate(&board), 0);
        board[300 * WIDTH..].fill([0, 60]);
        assert_eq!(estimate(&board), 0);
        board.reverse();
        assert_eq!(estimate(&board), 1);
    }
    #[test]
    fn increasing_brightness_is_penalised_on_the_last_row() {
        let mut board = vec![[0, 0]; WIDTH * HEIGHT];
        for (index, p) in board.iter_mut().enumerate() {
            p[1] = (index % WIDTH / 100 * 30) as u8;
        }
        assert_eq!(estimate(&board), 1);
        board.reverse();
        assert_eq!(estimate(&board), 0);
    }
}
