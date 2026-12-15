clc; rng(0);
imgs = {'Airplane.bmp','Baboon.bmp','Barbara.bmp','Boat.bmp','Peppers.bmp'};
for i = 1:5
    I = double(imread(imgs{i}));
    if ndims(I) == 3, I = double(rgb2gray(uint8(I))); end
    for p = [10000 20000]
        [perf,st,side] = Embed_data(I,p);
        if perf(1,1) == 0, fprintf('%s %d: gagal\n',imgs{i},p); continue; end
        [X,b] = Extract_data(st,side); sent = [side.layer.bits];
        fprintf('%s p=%d cap=%d PSNR=%.2f EER=%g identik=%d\n',imgs{i},p,perf(1,1),perf(3,1), ...
            mean(b~=sent)+abs(numel(b)-numel(sent)),isequal(X,I));
    end
end
