OUT := ../../output/slides.pdf

.PHONY: all clean

all: $(OUT)

$(OUT): slides.tex
	mkdir -p ../../output
	if command -v tectonic >/dev/null 2>&1; then \
		tectonic -o ../../output slides.tex; \
	elif command -v xelatex >/dev/null 2>&1; then \
		xelatex -interaction=nonstopmode -halt-on-error slides.tex && \
		xelatex -interaction=nonstopmode -halt-on-error slides.tex && \
		cp slides.pdf $(OUT); \
	else \
		echo "Install tectonic or xelatex to build slides.pdf" >&2; exit 1; \
	fi

clean:
	rm -f slides.aux slides.log slides.nav slides.out slides.snm slides.toc slides.pdf
