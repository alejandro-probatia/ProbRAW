//! Lab D50 surface comparison on the same 11 x 11 RGB faces as profile/gamut.py.
//! The displayed fraction counts surface samples. It is not a volume estimate.
use serde_json::json;
use std::{
    collections::BTreeMap,
    io::{Seek, Write},
    path::Path,
    process::{Command, Stdio},
};
type V = [f64; 3];
type Matrix = [V; 3];
const WHITE: V = [0.9642956764295677, 1., 0.8251046025104605];

// RGB colourspaces in the reference catalogue, adapted to D50 with Bradford.
fn matrix(name: &str) -> Option<Matrix> {
    Some(match name {
        "sRGB" => [
            [0.43607604039607717, 0.38516837752668875, 0.1431003425039186],
            [0.2224553431427219, 0.7169184095821872, 0.06062853908484563],
            [0.013900077379905694, 0.09708557596501245, 0.714075120486404],
        ],
        "Adobe RGB" => [
            [0.6097759990138086, 0.20530170974129144, 0.14922189347519924],
            [0.31111973614574245, 0.6256497313078926, 0.06322071047155764],
            [0.01946948821528104, 0.06087987926519875, 0.744756737977439],
        ],
        "ProPhoto RGB" => [
            [0.7977, 0.1352, 0.0313],
            [0.288, 0.7119, 0.0001],
            [0., 0., 0.8249],
        ],
        _ => return None,
    })
}
fn dot(a: V, b: V) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}
fn delta(a: V, b: V) -> V {
    std::array::from_fn(|i| a[i] - b[i])
}
fn cross(a: V, b: V) -> V {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}
fn lab(m: Matrix, rgb: V) -> V {
    let t = 6. / 29.;
    let [x, y, z] = std::array::from_fn(|i| {
        let v = dot(m[i], rgb) / WHITE[i];
        if v > t * t * t {
            v.cbrt()
        } else {
            v / (3. * t * t) + 4. / 29.
        }
    });
    [116. * y - 16., 500. * (x - y), 200. * (y - z)]
}
fn in_standard(m: Matrix, lab: V) -> bool {
    let y = (lab[0] + 16.) / 116.;
    let f = [y + lab[1] / 500., y, y - lab[2] / 200.];
    let xyz = std::array::from_fn(|i| {
        let t = 6. / 29.;
        let v = f[i];
        WHITE[i]
            * if v > t {
                v * v * v
            } else {
                3. * t * t * (v - 4. / 29.)
            }
    });
    let [a, b, c]: Matrix = std::array::from_fn(|i| [m[0][i], m[1][i], m[2][i]]);
    let det = dot(a, cross(b, c));
    [cross(b, c), cross(c, a), cross(a, b)]
        .into_iter()
        .all(|row| (-1e-4..=1.0001).contains(&(dot(xyz, row) / det)))
}
fn mesh() -> (Vec<V>, Vec<[usize; 4]>) {
    let mut ids = BTreeMap::new();
    let mut points = vec![];
    let mut quads = vec![];
    for (axis, u, v) in [(0, 1, 2), (1, 0, 2), (2, 0, 1)] {
        for fixed in [0, 10] {
            for i in 0..10 {
                for j in 0..10 {
                    quads.push([(0, 0), (1, 0), (1, 1), (0, 1)].map(|(di, dj)| {
                        let mut p = [0; 3];
                        p[axis] = fixed;
                        p[u] = i + di;
                        p[v] = j + dj;
                        *ids.entry(p).or_insert_with(|| {
                            points.push(p.map(|n| n as f64 * 0.1));
                            points.len() - 1
                        })
                    }));
                }
            }
        }
    }
    (points, quads)
}
pub(crate) fn sample(name: &str, rgb: &[V]) -> Result<Vec<V>, String> {
    if let Some(m) = matrix(name) {
        return Ok(rgb.iter().map(|&p| lab(m, p)).collect());
    }
    let path = Path::new(name);
    if !path.is_absolute() || !path.is_file() {
        return Err("Seleccione un perfil ICC RGB válido".into());
    }
    let exe = crate::desktop_tool(&["xicclu", "icclu"])
        .ok_or("Se necesita xicclu o icclu en PATH para consultar el ICC")?;
    let mut input = tempfile::tempfile().map_err(|e| e.to_string())?;
    for [r, g, b] in rgb {
        // Ten significant digits, including small near-black channel values.
        // A one-decimal mesh coordinate is insufficient for a pixel reading.
        writeln!(input, "{r:.9e} {g:.9e} {b:.9e}").map_err(|e| e.to_string())?;
    }
    input.rewind().map_err(|e| e.to_string())?;
    let mut command = Command::new(exe);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x08000000);
    }
    let output = command
        .args(["-v0", "-ff", "-ir", "-pl"])
        .arg(path)
        .stdin(Stdio::from(input))
        .output()
        .map_err(|e| e.to_string())?;
    let points = String::from_utf8_lossy(&output.stdout)
        .lines()
        .filter_map(|line| {
            let mut n = line.split_whitespace();
            let mut p = [0.; 3];
            for v in &mut p {
                *v = n.next()?.parse::<f64>().ok()?;
            }
            p.iter().all(|v| v.is_finite()).then_some(p)
        })
        .collect::<Vec<_>>();
    if !output.status.success() || points.len() != rgb.len() {
        return Err("El perfil no proporciona una superficie RGB a Lab completa".into());
    }
    Ok(points)
}

struct Face([usize; 3], V);
impl Face {
    fn elevation(&self, points: &[V], p: V) -> f64 {
        dot(self.1, delta(p, points[self.0[0]]))
    }
}
// Incremental convex hull. Orient every supporting plane away from an
// interior point of the initial tetrahedron. Only the horizon edges survive.
fn hull(p: &[V]) -> Result<Vec<Face>, String> {
    let far = |distance: &dyn Fn(V) -> f64| {
        (0..p.len())
            .max_by(|&i, &j| distance(p[i]).total_cmp(&distance(p[j])))
            .unwrap()
    };
    let a = 0;
    let b = far(&|x| dot(delta(x, p[a]), delta(x, p[a])));
    let c = far(&|x| {
        let v = cross(delta(x, p[a]), delta(p[b], p[a]));
        dot(v, v)
    });
    let axis = cross(delta(p[b], p[a]), delta(p[c], p[a]));
    let d = far(&|x| dot(axis, delta(x, p[a])).abs());
    if dot(axis, delta(p[d], p[a])).abs() < 1e-8 {
        return Err("Perfil sin volumen de color medible".into());
    }
    let center = std::array::from_fn(|i| (p[a][i] + p[b][i] + p[c][i] + p[d][i]) * 0.25);
    let plane = |[i, j, k]: [usize; 3]| {
        let normal = cross(delta(p[j], p[i]), delta(p[k], p[i]));
        let mut size = dot(normal, normal).sqrt();
        if size < 1e-12 {
            return None;
        }
        if dot(normal, delta(center, p[i])) > 0. {
            size = -size;
        }
        Some(Face([i, j, k], normal.map(|x| x / size)))
    };
    let mut faces = [[a, b, c], [a, b, d], [a, c, d], [b, c, d]]
        .into_iter()
        .filter_map(plane)
        .collect::<Vec<_>>();
    for (i, &point) in p.iter().enumerate() {
        let mut rim = BTreeMap::new();
        faces.retain(|face| {
            if face.elevation(p, point) <= 1e-9 {
                return true;
            }
            let [x, y, z] = face.0;
            for (j, k) in [(x, y), (y, z), (z, x)] {
                *rim.entry((j.min(k), j.max(k))).or_insert(0) += 1;
            }
            false
        });
        faces.extend(
            rim.into_iter()
                .filter(|(_, n)| *n == 1)
                .filter_map(|((j, k), _)| plane([i, j, k])),
        );
    }
    Ok(faces)
}
fn count(points: &[V], target: &str, surface: &[V]) -> Result<usize, String> {
    if let Some(m) = matrix(target) {
        return Ok(points.iter().filter(|&&p| in_standard(m, p)).count());
    }
    let faces = hull(surface)?;
    Ok(points
        .iter()
        .filter(|&&p| faces.iter().all(|f| f.elevation(surface, p) <= 1e-8))
        .count())
}
pub(crate) fn membership(points: &[V], target: &str) -> Result<Vec<bool>, String> {
    if target.is_empty() {
        return Ok(vec![false; points.len()]);
    }
    if let Some(m) = matrix(target) {
        return Ok(points.iter().map(|&p| in_standard(m, p)).collect());
    }
    let surface = sample(target, &mesh().0)?;
    let faces = hull(&surface)?;
    Ok(points
        .iter()
        .map(|&p| faces.iter().all(|f| f.elevation(&surface, p) <= 1e-8))
        .collect())
}
pub fn gamut_pair(a: &str, b: &str) -> Result<String, String> {
    let (rgb, quads) = mesh();
    let x = sample(a, &rgb)?;
    let y = sample(b, &rgb)?;
    let inside = [count(&x, b, &y)?, count(&y, a, &x)?];
    let extreme = x
        .iter()
        .chain(&y)
        .any(|v| !(-0.001..=100.001).contains(&v[0]) || v[1].hypot(v[2]) > 220.);
    Ok(json!({"wire":x,"solid":y,"quads":quads,"inside":inside,"extreme":extreme}).to_string())
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn mesh_has_no_duplicate_vertices() {
        let (rgb, quads) = mesh();
        assert_eq!((rgb.len(), quads.len()), (602, 600));
        for name in ["sRGB", "Adobe RGB", "ProPhoto RGB"] {
            let points = sample(name, &rgb).unwrap();
            assert_eq!(count(&points, name, &points).unwrap(), 602);
            assert_eq!(count(&points, "custom", &points).unwrap(), 602);
        }
        assert!(!in_standard(matrix("sRGB").unwrap(), [55., 118., 120.]));
    }
}
