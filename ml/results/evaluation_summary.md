# Bidirectional Inter-Session EMG Evaluation Benchmark

**Generated:** 2026-11-07 16:49:58  
**Protocol:** Bidirectional 2-Fold Cross-Session (Session 1 $\leftrightarrow$ Session 2)

| Model | S1 $\rightarrow$ S2 Acc (%) | S2 $\rightarrow$ S1 Acc (%) | Mean Accuracy (%) | Macro F1 | Relax FAR (%) | Inf. Time ($\mu$s) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **MLP (16-12-4)** | 94.1% | 95.9% | **95.0%** | 0.950 | 0.0% | 6.3 |
| **Random Forest** | 90.5% | 91.4% | **91.0%** | 0.909 | 0.0% | 308.2 |
| **SVM (RBF)** | 99.9% | 99.0% | **99.5%** | 0.995 | 0.0% | 134.6 |
| **XGBoost** | 98.9% | 88.7% | **93.8%** | 0.937 | 0.0% | 10.5 |
