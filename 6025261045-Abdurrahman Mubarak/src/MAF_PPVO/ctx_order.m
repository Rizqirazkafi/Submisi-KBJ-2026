function [c,cp] = ctx_order(M, val, i, LL)
%M: matriks hasil pengurutan global dari sort_layer. memiliki 18 kolom. 
%val: pixel yang akan diprediksi.
%Rentang pencarian kandidat konteks L = 40.

%Mengambil 40 baris pixel pada sekuens global yang berada setelah pixel target i "For the globally sorted pixel sequence $\mathcal{P}$, let $x_{\sigma(i)}$ denote the current pixel to be predicted.
% Section 3.2, paragraf 1 (hal. 4–5)."
w = i+1:i+LL;

%Perhitungan pixel value similarity Section 3.2, sub-bagian (1) Pixel-value similarity, Persamaan (12) & Persamaan (13) (hal. 5)"
Fd   = sqrt(sum((M(w,6:end) - M(i,6:end)).^2, 2));

%Section 3.2, sub-bagian (2) Absolute prediction-value difference,
DAA  = abs(M(i,4) - val(w));

%Section 3.2, sub-bagian (3) Absolute local complexity difference, Persamaan (15) (hal. 5).g
CPAA = abs(M(i,5) - M(w,5));

%Section 3.2, sub-bagian (4) Multi-attribute fusion, kalimat pertama (hal.
%5). "After the three attributes are computed and normalized, they are combined to form a unified context-evaluation metric."
Fd   = (Fd   - min(Fd))   ./ (max(Fd)   - min(Fd));
DAA  = (DAA  - min(DAA))  ./ (max(DAA)  - min(DAA));
CPAA = (CPAA - min(CPAA)) ./ (max(CPAA) - min(CPAA));

%Section 3.2, sub-bagian (4) Multi-attribute fusion, Persamaan (16)
D = 0.4*Fd + 0.4*DAA + 0.2*CPAA;

%Section 3.2, sub-bagian (4) Multi-attribute fusion, kalimat ketiga (hal.
%5) dan Fig. 4 & Fig. 5."The candidate pixels are finally sorted in ascending order according to SJ, ..."
[~,ID] = sort(D,'ascend');           % nilai terendah menempati urutan pertama

%...producing the context selection sequence Section 3.2 (akhir sub-bagian
%4) dan awal Section 3.3 (hal. 5) 
c  = val(w);   c  = c(ID);
cp = M(w,5);   cp = cp(ID);
end
