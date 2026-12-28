"""
Pipeline Logging Module - Enhanced logging and progress tracking for PDF extraction
Provides structured logging with timestamps, levels, and progress information
"""

import sys
from datetime import datetime
from typing import Dict, Any, Optional, List
from pathlib import Path
import json
import platform


class PipelineLogger:
    """Enhanced logger for PDF extraction pipeline with structured output."""
    
    # Log levels
    DEBUG = "DEBUG"
    INFO = "INFO"
    SUCCESS = "SUCCESS"
    WARNING = "WARNING"
    ERROR = "ERROR"
    
    # ANSI color codes
    COLORS = {
        "DEBUG": "\033[36m",      # Cyan
        "INFO": "\033[37m",       # White
        "SUCCESS": "\033[32m",    # Green
        "WARNING": "\033[33m",    # Yellow
        "ERROR": "\033[31m",      # Red
        "RESET": "\033[0m",
        "BOLD": "\033[1m",
    }
    
    # Symbols - use ASCII on Windows, Unicode elsewhere
    SYMBOLS = {
        "success": "✓" if platform.system() != "Windows" else "OK",
        "failure": "✗" if platform.system() != "Windows" else "FAIL",
        "warning": "⚠" if platform.system() != "Windows" else "WARN",
    }
    
    def __init__(self, file_name: str = "", verbose: bool = True, log_file: Optional[Path] = None):
        """
        Initialize logger.
        
        Args:
            file_name: Name of the PDF file being processed
            verbose: Whether to print to stdout
            log_file: Optional path to log file
        """
        self.file_name = file_name
        self.verbose = verbose
        self.log_file = log_file
        self.log_entries: List[Dict[str, Any]] = []
        self.start_time = datetime.now()
        self.section_times: Dict[str, float] = {}
        
    def _format_message(self, level: str, section: str, message: str, details: str = "") -> str:
        """Format log message with colors and structure."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        # Only use colors on Unix-like systems
        if sys.stdout.isatty() and platform.system() != "Windows":
            color = self.COLORS.get(level, "")
            reset = self.COLORS["RESET"]
            bold = self.COLORS["BOLD"]
            
            # Format: [TIME] [LEVEL] [SECTION] Message (details)
            msg = f"[{timestamp}] {color}{level:8}{reset} [{section:20}] {message}"
            if details:
                msg += f"\n             {color}{details}{reset}"
        else:
            # Windows or no color support - plain ASCII
            msg = f"[{timestamp}] [{level:8}] [{section:20}] {message}"
            if details:
                msg += f"\n             {details}"
        
        return msg
    
    def _log(self, level: str, section: str, message: str, details: str = "", **kwargs):
        """Internal logging method."""
        formatted = self._format_message(level, section, message, details)
        
        # Log to stdout
        if self.verbose:
            try:
                print(formatted)
            except UnicodeEncodeError:
                # Fallback for Windows console encoding issues
                print(formatted.encode('utf-8', errors='replace').decode('utf-8'))
        
        # Store in memory
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "level": level,
            "section": section,
            "message": message,
            "details": details,
            "file": self.file_name,
            **kwargs
        }
        self.log_entries.append(log_entry)
        
        # Write to file
        if self.log_file:
            try:
                with open(self.log_file, "a", encoding='utf-8') as f:
                    f.write(formatted + "\n")
            except Exception as e:
                print(f"Warning: Could not write to log file: {e}", file=sys.stderr)
    
    def debug(self, section: str, message: str, details: str = ""):
        """Log debug message."""
        self._log(self.DEBUG, section, message, details)
    
    def info(self, section: str, message: str, details: str = ""):
        """Log info message."""
        self._log(self.INFO, section, message, details)
    
    def success(self, section: str, message: str, details: str = ""):
        """Log success message."""
        self._log(self.SUCCESS, section, message, details)
    
    def warning(self, section: str, message: str, details: str = ""):
        """Log warning message."""
        self._log(self.WARNING, section, message, details)
    
    def error(self, section: str, message: str, details: str = ""):
        """Log error message."""
        self._log(self.ERROR, section, message, details)
    
    def step_start(self, step_num: int, step_name: str, description: str = ""):
        """Log the start of a processing step."""
        self.section_times[step_name] = datetime.now()
        msg = f"[Step {step_num}] {step_name}"
        if description:
            self.info(f"STEP {step_num:02d}", msg, description)
        else:
            self.info(f"STEP {step_num:02d}", msg)
    
    def step_success(self, step_num: int, step_name: str, details: str = ""):
        """Log successful completion of a processing step."""
        elapsed = self._get_elapsed(step_name)
        sym = self.SYMBOLS["success"]
        msg = f"{sym} {step_name} completed"
        full_details = f"{details} (took {elapsed:.1f}s)" if details else f"(took {elapsed:.1f}s)"
        self.success(f"STEP {step_num:02d}", msg, full_details)
    
    def step_failed(self, step_num: int, step_name: str, error_msg: str):
        """Log failed processing step."""
        elapsed = self._get_elapsed(step_name)
        sym = self.SYMBOLS["failure"]
        msg = f"{sym} {step_name} failed"
        self.error(f"STEP {step_num:02d}", msg, f"{error_msg} (took {elapsed:.1f}s)")
    
    def step_warning(self, step_num: int, step_name: str, warning_msg: str):
        """Log warning during processing step."""
        sym = self.SYMBOLS["warning"]
        self.warning(f"STEP {step_num:02d}", step_name, f"{sym} {warning_msg}")
    
    def _get_elapsed(self, section_name: str) -> float:
        """Get elapsed time since section start."""
        if section_name in self.section_times:
            elapsed = (datetime.now() - self.section_times[section_name]).total_seconds()
            return elapsed
        return 0.0
    
    def metrics(self, metric_name: str, **values):
        """Log metrics with key-value pairs."""
        details = " | ".join([f"{k}: {v}" for k, v in values.items()])
        self.info("METRICS", metric_name, details)
    
    def summary(self) -> Dict[str, Any]:
        """Generate summary of extraction process."""
        total_time = (datetime.now() - self.start_time).total_seconds()
        error_count = sum(1 for entry in self.log_entries if entry["level"] == self.ERROR)
        warning_count = sum(1 for entry in self.log_entries if entry["level"] == self.WARNING)
        success_count = sum(1 for entry in self.log_entries if entry["level"] == self.SUCCESS)
        
        return {
            "file": self.file_name,
            "total_time_seconds": round(total_time, 2),
            "steps_succeeded": success_count,
            "warnings": warning_count,
            "errors": error_count,
            "log_entries": len(self.log_entries),
            "status": "failed" if error_count > 0 else "completed"
        }
    
    def print_summary(self):
        """Print summary to console."""
        summary = self.summary()
        self.info("SUMMARY", f"Processing completed in {summary['total_time_seconds']:.1f}s",
                 f"Successes: {summary['steps_succeeded']} | Warnings: {summary['warnings']} | Errors: {summary['errors']}")
    
    def to_json(self) -> Dict[str, Any]:
        """Export logs as JSON-serializable dictionary."""
        return {
            "file": self.file_name,
            "start_time": self.start_time.isoformat(),
            "end_time": datetime.now().isoformat(),
            "total_seconds": round((datetime.now() - self.start_time).total_seconds(), 2),
            "entries": self.log_entries,
            "summary": self.summary()
        }
