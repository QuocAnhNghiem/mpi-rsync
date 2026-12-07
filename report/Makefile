# Build with pdflatex if available, otherwise with tectonic (no TeX Live needed).
PDFLATEX ?= pdflatex
TECTONIC ?= tectonic
LATEXFLAGS ?= -interaction=nonstopmode -halt-on-error -file-line-error

.PHONY: all clean
.DELETE_ON_ERROR:

all: report.pdf

report.pdf: report.tex
	@if command -v $(PDFLATEX) >/dev/null 2>&1; then \
	    $(PDFLATEX) $(LATEXFLAGS) $<; $(PDFLATEX) $(LATEXFLAGS) $<; \
	else \
	    $(TECTONIC) $<; \
	fi

clean:
	$(RM) report.aux report.log report.out report.nav report.snm report.toc report.pdf
