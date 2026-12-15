clc; clear; close all; rng(0);
imgs     = {'barbara.bmp'};      % tambah: 'Baboon.bmp','Barbara.bmp','Boat.bmp','Peppers.bmp'
payloads = 10000;                 % mis. 10000:2000:40000 ; 20000 untuk Tabel 5/8
verify   = true;                  % jalankan dekoder & cek pemulihan
results  = [];
for i = 1:numel(imgs)
    I = double(imread(imgs{i}));
    if ndims(I) == 3, I = double(rgb2gray(uint8(I))); end
    for p = payloads
        [perf,stego,side] = Embed_data(I,p);
        if perf(1,1) == 0
            fprintf('%s %d bit: kapasitas tidak tercapai\n',imgs{i},p); continue
        end
        fprintf('%s | payload %d | PSNR %.2f dB | SSIM %.4f | n*=%d | %.1f s\n', ...
                imgs{i},perf(1,1),perf(3,1),perf(2,1),perf(4,1),perf(5,1));
        rec = [i p perf(:,1)'];
        if verify
            tic; [X,bits] = Extract_data(stego,side); te = toc;
            sent = [side.layer.bits];
            EER = mean(bits ~= sent) + abs(numel(bits)-numel(sent));
            fprintf('   ekstraksi %.1f s | EER = %g | citra identik = %d\n',te,EER,isequal(X,I));
            rec = [rec EER isequal(X,I) te]; %#ok<AGROW>
        end
        results = [results; {rec}]; %#ok<AGROW>
    end
end
save('PVOperformance.mat','results');
