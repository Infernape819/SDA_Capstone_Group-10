@echo off
chcp 65001 > nul
echo ============================================================
echo  Education-Innovation Gap Pipeline
echo ============================================================
echo.

set PYTHON=python
set LOG_DIR=%~dp0logs
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"

:: ── Stage 1 ──────────────────────────────────────────────────
echo [%time%] Starting Stage 1: Build Syllabus Corpus ...
%PYTHON% "%~dp0\01_build_syllabus_corpus.py" >> "%LOG_DIR%\01.log" 2>&1
if %errorlevel% neq 0 (
    echo [FAILED] Stage 1 failed. Check logs\01.log for details.
    goto :error
)
echo [%time%] Stage 1 done.

:: ── Stage 2 ──────────────────────────────────────────────────
echo [%time%] Starting Stage 2: Build Paper TF Vectors ...
%PYTHON% "%~dp0\02_build_paper_tf.py" >> "%LOG_DIR%\02.log" 2>&1
if %errorlevel% neq 0 (
    echo [FAILED] Stage 2 failed. Check logs\02.log for details.
    goto :error
)
echo [%time%] Stage 2 done.

:: ── Stage 3 ──────────────────────────────────────────────────
echo [%time%] Starting Stage 3: Compute BIDF ...
%PYTHON% "%~dp0\03_compute_bidf.py" >> "%LOG_DIR%\03.log" 2>&1
if %errorlevel% neq 0 (
    echo [FAILED] Stage 3 failed. Check logs\03.log for details.
    goto :error
)
echo [%time%] Stage 3 done.

:: ── Stage 4 ──────────────────────────────────────────────────
echo [%time%] Starting Stage 4: Compute Gap ...
%PYTHON% "%~dp0\04_compute_gap.py" >> "%LOG_DIR%\04.log" 2>&1
if %errorlevel% neq 0 (
    echo [FAILED] Stage 4 failed. Check logs\04.log for details.
    goto :error
)
echo [%time%] Stage 4 done.

:: ── All done ─────────────────────────────────────────────────
echo.
echo ============================================================
echo  All stages completed successfully!
echo  Results: D:\CapstoneData\OSP\processed\gap_results.csv
echo ============================================================
goto :end

:error
echo.
echo Pipeline stopped due to error. Fix the issue and re-run.
echo (Already-completed stages will be skipped automatically.)
pause
exit /b 1

:end
pause
