LATEXMK = latexmk -pdf -shell-escape -interaction=nonstopmode -halt-on-error

.PHONY: all clean distclean rebuild

default: all clean

all:
	cd report && $(LATEXMK) report.tex

clean:
	cd report && $(LATEXMK) -c report.tex
