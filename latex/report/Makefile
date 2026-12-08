OUT := ../../output/report.pdf

.PHONY: all clean

all: $(OUT)

$(OUT): report.tex
	mkdir -p ../../output
	if command -v tectonic >/dev/null 2>&1; then \
		tectonic -o ../../output report.tex; \
	elif command -v xelatex >/dev/null 2>&1; then \
		xelatex -interaction=nonstopmode -halt-on-error report.tex && \
		xelatex -interaction=nonstopmode -halt-on-error report.tex && \
		cp report.pdf $(OUT); \
	elif command -v lualatex >/dev/null 2>&1; then \
		lualatex -interaction=nonstopmode -halt-on-error report.tex && \
		lualatex -interaction=nonstopmode -halt-on-error report.tex && \
		cp report.pdf $(OUT); \
	else \
		echo "Install tectonic, xelatex or lualatex to build report.pdf" >&2; exit 1; \
	fi

clean:
	rm -f report.aux report.log report.out report.toc report.pdf
