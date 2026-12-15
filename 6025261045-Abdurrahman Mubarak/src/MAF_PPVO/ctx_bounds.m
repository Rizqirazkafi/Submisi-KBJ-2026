function [Pmax,Pmin,cpm] = ctx_bounds(M, val, i, LL, BN, t)
%M: Matriks terurut global (hasil sort_layer.m)
%val: Vektor intensitas piksel yang berlaku.
%i: Indeks piksel target saat ini (xi).
%LL: Rentang pencarian kandidat konteks (L=40).
%BN: Jumlah piksel konteks yang dipilih (n).
%t: Jumlah piksel ekstrem yang dirata-ratakan.
%Pmax: Nilai batas atas prediksi xu.
%min: Nilai batas bawah prediksi xl.
%cpm: Nilai rata-rata kompleksitas tekstur dari piksel target beserta n konteksnya.


%diurutkan ascending 
[c,cp] = ctx_order(M, val, i, LL);
v = sort(c(1:BN));


%rata2 piksel dibulatkan
Pmax = round(mean(v(end-t+1:end)));
Pmin = round(mean(v(1:t)));
if Pmax == Pmin, Pmin = Pmin - 1; end
cpm = (sum(cp(1:BN)) + M(i,5)) / (BN+1);
end
