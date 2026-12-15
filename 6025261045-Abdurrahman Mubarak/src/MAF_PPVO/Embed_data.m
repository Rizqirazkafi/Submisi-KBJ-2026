function [performance,stego,side] = Embed_data(I, purecapacity)
% Embedding 4 layer

performance = zeros(5,100);
II = I;
side = struct('LL',40,'payload',purecapacity);
side.lmIdx = find(II==255 | II==0);  side.lmVal = II(side.lmIdx);   % location map (tidak dikompres)
II(II==255) = 254;  II(II==0) = 1;
[mapList,EC_List,~,ED_List] = Construct_Map;
tic;
Pylod = ceil(purecapacity/4);  LL = side.LL;
Io = II; Capacy = 0; ok = true;
for Level = 1:4
    info8 = get_some_matrix_Eight_neighborhood(Io,Level);
    inf5 = info8(:,1:5);  F = info8(:,6:end);
    if Level == 1 %di layer 1
        [BN,BTP,~] = Select_Calculate_predicted(inf5,F,LL,Pylod);   % (n*,t*) dicari sekali
    end
    n = size(inf5,1);  od = 1:2:n;  ev = 2:2:n;                      
    [~,FE,FID,~,FSig,FIdx,FKey] = Calculate_predicted(inf5(od,:),F(od,:),LL,BN,BTP);
    [~,BE,BID,~,BSig,BIdx,BKey] = Calculate_predicted(inf5(ev,:),F(ev,:),LL,BN,BTP);
    msg = round(rand(1,Pylod+2));
    run_emb = @(T) embed_with_T(T,Io,FE,FID,FSig,FKey,BE,BID,BSig,BKey,mapList,EC_List,ED_List,Pylod,msg);

    % Pencarian T: CP_M terkecil (di antara semua nilai CP_M error) yang kapasitasnya >= Pylod.
    sk = unique([FKey;BKey]);
    if isempty(sk)
        T = inf;
    else
        lo = 1; hi = numel(sk);
        [~,numhi] = run_emb(sk(hi));
        if numhi >= Pylod
            while lo < hi
                mid = floor((lo+hi)/2);
                [~,nm] = run_emb(sk(mid));
                if nm >= Pylod, hi = mid; else, lo = mid+1; end
            end
        end
        T = sk(hi);
    end
    [st,num,ie] = run_emb(T);
    fk = FKey<=T;  bk = BKey<=T;
    if num < Pylod, ok = false; end
    fe = ie.fn_end-1;  be = ie.bb_end-1;
    FEs = FE(fk); BEs = BE(bk); FI = FIdx(fk); BI = BIdx(bk);
    last = [0 0];
    if fe > 0, last(1) = FI(fe); end
    if be > 0, last(2) = BI(be); end
    side.layer(Level) = struct('BN',BN,'BTP',BTP,'T',T,'a',[sum(FEs(1:fe)<3) sum(BEs(1:be)<3)], ...
                               'last',last,'map',ie.map,'mapID',ie.mapID,'bits',ie.bits);
    Capacy = Capacy + (num-1);          % num mulai dari 1 -> bit nyata = num-1
    Io = st;
end
stego = Io;
if ~ok, return; end
elapsedTime = toc;
[psnr,~] = imcpsnr(stego,I);
SSIMV = ssim(stego,I,'DynamicRange',255);   % PERBAIKAN: tanpa ini double dianggap rentang [0,1]
performance(:,1) = [Capacy;SSIMV;psnr;BN;elapsedTime];
end

function [st,num,ie] = embed_with_T(T,Io,FE,FID,FSig,FKey,BE,BID,BSig,BKey,mapList,EC_List,ED_List,Pylod,msg)
% Embedding hanya dengan error ber-CP_M <= T (urutan global dipertahankan).
fk = FKey<=T;  bk = BKey<=T;
[st,num,ie] = Secret_data_embedding(Io,FE(fk),FID(fk,:),BE(bk),BID(bk,:),mapList,EC_List,ED_List,FSig(fk),BSig(bk),Pylod,msg,[]);
end
