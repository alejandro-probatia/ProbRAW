        if std::env::var_os("QA_PROBRAW_HILOS").is_some() {
            unsafe extern "C" { fn pr_qa_opencv_threads() -> i32; }
            let blas=geometry::openblas().expect("OpenBLAS");
            #[cfg(windows)]
            let runtime=libraries::library("calibration").unwrap().with_file_name("vcomp140.dll");
            #[cfg(target_os="linux")]
            let runtime=libraries::library("raw").unwrap();
            // In the sealed Windows payload, vcomp140.dll is the dependency
            // beside the calibration LibRaw. On Linux dlopen resolves libgomp
            // through LibRaw. Both runtimes export the OpenMP C API.
            unsafe {
                let omp=libloading::Library::new(runtime).expect("OpenMP");
                type Query = unsafe extern "C" fn() -> i32;
                let max=omp.get::<Query>(b"omp_get_max_threads\0").unwrap();
                let threads=blas.get::<Query>(b"scipy_openblas_get_num_threads64_\0").unwrap();
                let value=serde_json::json!({
                    "opencv": pr_qa_opencv_threads(),
                    "blas":threads(),
                    "openmp":max(),
                    "scheduler":performance::batch_capacity(),
                    "variables":(["OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"].map(|key| std::env::var(key).ok()))
                });
                println!("{value}");
            }
            return ExitCode::SUCCESS;
        }
