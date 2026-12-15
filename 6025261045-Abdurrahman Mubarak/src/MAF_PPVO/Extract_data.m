function [X,bits] = Extract_data(Y, side)
% Dekoder: memulihkan citra asli dan bit rahasia dari citra stego Y.

X = Y; bl = cell(1,4);
for Level = 4:-1:1
    [X,bl{Level}] = extract_layer(X,Level,side.layer(Level),side.LL);
end
bits = [bl{1:4}];
X(side.lmIdx) = side.lmVal;          % kembalikan piksel batas 0/255
end

function [X,bits] = extract_layer(Y,Level,P,LL)
info8 = get_some_matrix_Eight_neighborhood(Y,Level);
inf5 = info8(:,1:5); F = info8(:,6:end); n = size(inf5,1);
sel = {1:2:n, 2:2:n};
St = struct('M',cell(1,2),'val',[],'p',[],'rE',[],'wait',[],'a',[]);
for q = 1:2
    M = sort_layer([inf5(sel{q},:) F(sel{q},:)]);
    St(q).M = M;  St(q).val = M(:,3);
    St(q).p = P.last(q);  St(q).rE = 0;  St(q).wait = 0;  St(q).a = P.a(q);
end
K = min(P.a(1),P.a(2));
PR.K = K;  PR.have = false(2,K+1);  PR.e = zeros(2,K+1);  PR.sig = zeros(2,K+1);
PR.idx = zeros(2,K+1);  PR.done = false(1,K+1);  PR.bits = cell(1,K+1);
guard = 0;
while ~(St(1).p<1 && St(1).wait==0 && St(2).p<1 && St(2).wait==0)
    [St,PR] = advance(St,PR,1,P,LL);
    [St,PR] = advance(St,PR,2,P,LL);
    guard = guard+1;
    if guard > 1e6, error('Dekoder macet: informasi sisi tidak konsisten.'); end
end
X = Y;
for q = 1:2
    M = St(q).M;
    X(sub2ind(size(X),M(:,1),M(:,2))) = St(q).val;
end
bits = [PR.bits{1:K}];
end

function [St,PR] = advance(St,PR,w,P,LL)
s = St(w); o = 3-w; K = PR.K;
while true
    if s.wait > 0
        if PR.done(s.wait), s.wait = 0; s.p = s.p-1; else, break; end
    end
    if s.p < 1, break; end
    p = s.p;
    [Pmax,Pmin,cpm] = ctx_bounds(s.M,s.val,p,LL,P.BN,P.BTP);
    if cpm > P.T, s.p = p-1; continue; end                  % CP_M di luar ambang: tidak pernah diubah
    y = s.val(p);
    if y > Pmin && y < Pmax, s.p = p-1; continue; end      % dalam interval prediksi
    if y >= Pmax, e = y-Pmax; sg = 1; else, e = Pmin-y; sg = -1; end
    if e >= 4                                               % shift set: geser balik
        s.val(p) = y-sg; s.p = p-1; continue;
    end
    s.rE = s.rE+1; k = s.a-s.rE+1;                          % peringkat dari awal di himpunan ES
    if k > K, s.p = p-1; continue; end                      % ES tanpa pasangan: tidak diubah
    PR.have(w,k) = true; PR.e(w,k) = e; PR.sig(w,k) = sg; PR.idx(w,k) = p;
    if PR.have(o,k)
        [o1,o2,b] = inv_pair(PR.e(1,k),PR.e(2,k),P.map);
        d = [PR.e(1,k)-o1, PR.e(2,k)-o2];
        s.val(PR.idx(w,k)) = s.val(PR.idx(w,k)) - PR.sig(w,k)*d(w);
        St(o).val(PR.idx(o,k)) = St(o).val(PR.idx(o,k)) - PR.sig(o,k)*d(o);
        PR.done(k) = true; PR.bits{k} = b;
        s.p = p-1;
    else
        s.wait = k; break;
    end
end
St(w) = s;
end

function [o1,o2,bits] = inv_pair(e1,e2,map)
% Inversi mapping 2D
persistent loc
if isempty(loc)
    loc = rot90([10 12 14 16; 5 7 9 15; 2 4 8 13; 1 3 6 11],3);
end
offs = [0 0; 1 0; 0 1; 1 1];
lab  = loc(e1+1,e2+1);  code = map(lab);
o1 = e1-offs(code+1,1);  o2 = e2-offs(code+1,2);
bin = loc(o1+1,o2+1);  A = [];
for i = 1:16
    [r,c] = find(loc==i);  t = map(i);
    r = r-offs(t+1,1);  c = c-offs(t+1,2);
    if r>=1 && c>=1 && loc(r,c)==bin, A(end+1) = t; end %#ok<AGROW>
end
bits = dec_bits(sort(A),code);
end

function b = dec_bits(A,code)
% Kebalikan aturan bit->kode pada fungsi embedding() di Secret_data_embedding.m
b = [];
switch sprintf('%d',A)
    case '012', tab = {1,[1 0]; 2,[1 1]; 0,0};
    case '013', tab = {1,[1 0]; 3,[1 1]; 0,0};
    case '023', tab = {3,[1 0]; 2,[1 1]; 0,0};
    case '123', tab = {1,[1 0]; 3,[1 1]; 2,0};
    case '01',  tab = {1,0; 0,1};
    case '02',  tab = {2,0; 0,1};
    case '03',  tab = {3,0; 0,1};
    case '12',  tab = {1,0; 2,1};
    case '13',  tab = {1,0; 3,1};
    case '23',  tab = {3,0; 2,1};
    otherwise,  return
end
for r = 1:size(tab,1)
    if tab{r,1} == code, b = tab{r,2}; return; end
end
end
