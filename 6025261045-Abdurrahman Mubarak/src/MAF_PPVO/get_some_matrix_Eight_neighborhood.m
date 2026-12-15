function [resorted_pre_sorted_inf_matrix] = get_some_matrix_Eight_neighborhood(to_be_processed_img, level)
[height, width] = size(to_be_processed_img);
inf_matrix = zeros(height * width / 4, 5);
F= zeros(height * width / 4, 13);%19 18 13

k = 0;
La = rem(level - 1, 2);
Lb = floor((level - 1) / 2);

c = 2;
s1 = 0.5;
gama = 0.2;
k_Euclid = 1 / 2;

%Penanganan batas dan partisi 4 layer "The image is first partitioned into four independent pixel layers, with each layer predicted...
% Section 2.1 (Non-local PPVO), Section 3.1, dan Fig. 2."
for i = 3 : height - 2
    for j = 3 : width - 2
        if rem(i, 2) == La && rem(j, 2) == Lb
            k = k + 1;
            %Ekstraksi 16 tetangga konteks pixel target "For the target pixel $x_i$, four directional prediction values are first calculated from its...
            % Section 3.1, paragraf 2 dan paragraf 6, serta Fig. 3"
            P1 = to_be_processed_img(i-1,j);
            P2 = to_be_processed_img(i,j-1);
            P3 = to_be_processed_img(i+1,j);
            P4 = to_be_processed_img(i,j+1);
            P5 = to_be_processed_img(i-1,j-1);
            P6 = to_be_processed_img(i+1,j-1);
            P7 = to_be_processed_img(i+1,j+1);
            P8 = to_be_processed_img(i-1,j+1);
            P9 = to_be_processed_img(i-2,j-1);
            P10 = to_be_processed_img(i-1,j-2);
            P11 = to_be_processed_img(i+1,j-2);
            P12 = to_be_processed_img(i+2,j-1);
            P13 = to_be_processed_img(i+2,j+1);
            P14 = to_be_processed_img(i+1,j+2);
            P15 = to_be_processed_img(i-1,j+2);
            P16 = to_be_processed_img(i-2,j+1);
            

            MeV=round(mean([P1,P2,P3,P4,P5,P6,P7,P8]));

            % %% Four-way prediction Section 3.1, Persamaan (5) dan Persamaan (6) (hal. 4)
            b=P1;d=P2;g=P3;e=P4;a=P5;f=P6;h=P7;c=P8;
            Ph  = (d + e) / 2;
            Pv  = (b + g) / 2;
            Pd1 = (a + h) / 2;
            Pd2 = (c + f) / 2;

            %% Four direction gradient
            Gh  = abs(d - e);
            Gv  = abs(b - g);
            Gd1 = abs(a - h);
            Gd2 = abs(c - f);

            %% Anti gradient weight Section 3.1, Persamaan (7) dan Persamaan (8) (hal. 4).
            eps = 1;
            w = 1 ./ ([Gh,Gv,Gd1,Gd2] + eps);

            %% Direction weighted Prediction
            predDir = sum(w .* [Ph,Pv,Pd1,Pd2]) / sum(w);

            %% Trimmed Mean "Specifically, the eight neighboring pixels are first sorted in ascending order..
            % Section 3.1, teks paragraf 4"
            v = sort([a,b,c,d,e,f,g,h]);
            predTrim = mean(v(2:7));      % Remove the largest one and the two smallest ones

            %% Adaptive fusion weight Section 3.1, Persamaan (9) dan Persamaan (10) (hal. 4)
            Gmin = min([Gh,Gv,Gd1,Gd2]);
            Gavg = mean([Gh,Gv,Gd1,Gd2]);
            %fusion coefficient 
            alpha = (Gavg - Gmin) / (Gavg + eps);
            alpha = max(0,min(1,alpha));
            %% Final predicted value
            pred = round(alpha * predDir + (1-alpha) * predTrim);

            %Penyusunan matriks informasi pixel "Finally, the fusion
            %prediction values of all pixels...
            % Section 3.1, paragraf 5 dan paragraf terakhir (hal. 4)
            inf_matrix(k, 1) = i;
            inf_matrix(k, 2) = j;
            inf_matrix(k, 3) = to_be_processed_img(i, j);
            inf_matrix(k, 4) = pred;

            %Perhitungan kompleksitas tekstur lokal Section 3.1, Persamaan (11) (hal. 4).
            inf_matrix(k, 5) = abs(P9 - P16)+abs(P10 - P5) + abs(P5 - P1) + abs(P1 - P8) + abs(P8 - P15) + abs(P2 - P4) + abs(P11 - P6) + abs(P6 - P3) + abs(P3 - P7) + abs(P7 - P14) + abs(P12 - P13)+ abs(P10 - P11) + abs(P9 - P5) + abs(P5 - P2) + abs(P2 - P6) + abs(P6 - P12) + abs(P1 - P3) + abs(P16 - P8) + abs(P8 - P4) + abs(P4 - P7) + abs(P7 - P13)+ abs(P15 - P14)...
                + abs(P9 - P10) + abs(P16 - P1) + abs(P1 - P2) + abs(P2 - P11) + abs(P8 - P6) + abs(P15 - P4) + abs(P4 - P3) + abs(P3 - P12) + abs(P14 - P13) + abs(P16 - P15) + abs(P9 - P1) + abs(P1 - P4) + abs(P4 - P14) + abs(P5 - P7) + abs(P10 - P2) + abs(P2 - P3) + abs(P3 - P13) + abs(P11 - P12);
            F(k,:)=[P1,P2,P3,P4,P5,P6,P7,P8,MeV,Ph,Pv,Pd1,Pd2];   % Eq. 12

        end
    end
end

inf_matrix = inf_matrix(1 : k, :);  
F = F(1 : k, :);  

%Sort it
inf_matrixC=[inf_matrix F];% Merge the feature sets to follow the sorting
resorted_pre_sorted_inf_matrix=inf_matrixC;
