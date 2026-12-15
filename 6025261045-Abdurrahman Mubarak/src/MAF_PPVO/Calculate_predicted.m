%gabungan kalkulasi parameter optimal prediksi 

function [Pre_V,ERR,ID_OP,CP_ID,Sig_flag,SeqIdx,Key] = Calculate_predicted(inf_matrix,F,LL,BN,BTP)
M = sort_layer([inf_matrix F]);
L = size(M,1); val = M(:,3);
n = max(L-LL,0);
Pre_V = zeros(n,1); ERR = zeros(n,1); ID_OP = zeros(n,2);
Sig_flag = zeros(n,1); SeqIdx = zeros(n,1); CP_M = zeros(n,1);
k = 0;
for i = 1:n
    [Pmax,Pmin,cpm] = ctx_bounds(M,val,i,LL,BN,BTP);
    PP = val(i);
    if PP >= Pmax
        k = k+1; Pre_V(k) = Pmax; ERR(k) = PP-Pmax; Sig_flag(k) = 1;
    elseif PP <= Pmin
        k = k+1; Pre_V(k) = Pmin; ERR(k) = Pmin-PP; Sig_flag(k) = -1;
    else
        continue
    end
    ID_OP(k,:) = M(i,1:2); SeqIdx(k) = i; CP_M(k) = cpm;
end
Pre_V = Pre_V(1:k); ERR = ERR(1:k); ID_OP = ID_OP(1:k,:);
Sig_flag = Sig_flag(1:k); SeqIdx = SeqIdx(1:k); CP_M = CP_M(1:k);
[~,CP_ID] = sort(CP_M,'ascend');
Key = CP_M;
end
