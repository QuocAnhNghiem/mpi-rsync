# Build with pdflatex if available, otherwise with tectonic (no TeX Live needed).
PDFLATEX ?= pdflatex
TECTONIC ?= tectonic
LATEXFLAGS ?= -interaction=nonstopmode -halt-on-error -file-line-error

.PHONY: all clean
.DELETE_ON_ERROR:

all: presentation.pdf

presentation.pdf: presentation.tex
	@if command -v $(PDFLATEX) >/dev/null 2>&1; then \
	    $(PDFLATEX) $(LATEXFLAGS) $<; $(PDFLATEX) $(LATEXFLAGS) $<; \
	else \
	    $(TECTONIC) $<; \
	fi

clean:
	$(RM) presentation.aux presentation.log presentation.out presentation.nav presentation.snm presentation.toc presentation.pdf
