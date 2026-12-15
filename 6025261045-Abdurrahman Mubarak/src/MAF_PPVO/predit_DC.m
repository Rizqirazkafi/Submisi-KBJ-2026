

function [ERR,CP_M,Num_ER,k,NC] = predit_DC(inf5,LL,F)

M = sort_layer([inf5 F]);
L = size(M,1); val = M(:,3);
ERR = zeros(L-LL,100); CP_M = zeros(L-LL,100);
Num_ER = zeros(1,100); NC = zeros(2,100); k = 0;
for i = 1:L-LL
    [c,cp] = ctx_order(M,val,i,LL);
    PP = M(i,3); k = 0;
    for j1 = 8:4:40
        TP = min(j1/2,10);
        for j2 = 2:2:TP
            k = k+1; NC(1,k) = j1; NC(2,k) = j2;
            v = sort(c(1:j1));
            Pmax = round(mean(v(end-j2+1:end)));
            Pmin = round(mean(v(1:j2)));
            if Pmax == Pmin, Pmin = Pmin-1; end
            if PP >= Pmax
                Num_ER(k) = Num_ER(k)+1; ERR(Num_ER(k),k) = PP-Pmax;
                CP_M(Num_ER(k),k) = (sum(cp(1:j1)) + M(i,5))/(j1+1);
            elseif PP <= Pmin
                Num_ER(k) = Num_ER(k)+1; ERR(Num_ER(k),k) = Pmin-PP;
                CP_M(Num_ER(k),k) = (sum(cp(1:j1)) + M(i,5))/(j1+1);
            end
        end
    end
end
end
