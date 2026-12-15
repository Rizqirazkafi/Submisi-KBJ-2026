function M = sort_layer(M)
% Pengurutan global (Sec. 3.1) berdasarkan nilai prediksi x "The pixels are first arranged in ascending order according to their prediction values $\mathcal{X}$
% Section 3.1 (hal. 4, paragraf terakhir)"
n = size(M,1);
[~,o] = sortrows([M(:,4) (1:n)']);
M = M(o,:);

%Mengurutkan ulang dalam tiap kelompok prediksi 
mark = 1; d = 1;
for i = 2:n
    if M(i,4) ~= M(i-1,4)
        seg = mark:i-1; m = numel(seg);

        if d == 1
            [~,s] = sortrows([M(seg,5) (1:m)']); %apabila 
        else
            [~,s] = sortrows([M(seg,5) (1:m)'],[-1 2]);
        end
        M(seg,:) = M(seg(s),:);
        mark = i; d = -d;
    end
end
end
