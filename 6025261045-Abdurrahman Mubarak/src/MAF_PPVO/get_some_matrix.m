function [inf_matrix,F] = get_some_matrix(to_be_processed_img, level)
[height, width] = size(to_be_processed_img);
inf_matrix = zeros(height * width / 4, 5);
F= zeros(height * width / 4, 18);%19
% F= zeros(height * width / 4, 21);%19

k = 0;
a = rem(level - 1, 2);
b = floor((level - 1) / 2);

c = 2;
s1 = 0.5;
gama = 0.2;
k_Euclid = 1 / 2;

for i = 3 : height - 2
    for j = 3 : width - 2
        if rem(i, 2) == a && rem(j, 2) == b
            k = k + 1;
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


            A1 = (abs(P4 - P9) - abs(P1 - P14)) / 255;
            A2 = (abs(P3 - P10) - abs(P13 - P2)) / 255;
            A3 = (abs(P2 - P16) - abs(P11 - P1)) / 255;
            A4 = (abs(P3 - P15) - abs(P12 - P4)) / 255;

            A5 = (abs(P2 - P9) - abs(P12 - P2)) / 255;
            A6 = (abs(P4 - P16) - abs(P13 - P4)) / 255;
            A7 = (abs(P1 - P10) - abs(P15 - P1)) / 255;
            A8 = (abs(P3 - P11) - abs(P14 - P3)) / 255;

            S1 = s1 - c * A1 *(s1 - 1); 
            S2 = s1 - c * A2 *(s1 - 1); 
            S3 = s1 - c * A3 *(s1 - 1); 
            S4 = s1 - c * A4 *(s1 - 1); 

            S5 = s1 - c * A5 *(s1 - 1); 
            S6 = s1 - c * A6 *(s1 - 1); 
            S7 = s1 - c * A7 *(s1 - 1); 
            S8 = s1 - c * A8 *(s1 - 1); 

            s_ = (S1 + (S2-S1)*S3)/(1 - (S4-S3)*(S2-S1));
            t_ = (S3 + (S4-S3)*S1)/(1 - (S4-S3)*(S2-S1));
            s_ = s_ * sqrt(2);
            t_ = t_ * sqrt(2);



            a_ = (S5 + (S6-S5)*S7)/(1 - (S8-S7)*(S6-S5));
            b_ = (S7 + (S8-S7)*S5)/(1 - (S8-S7)*(S6-S5));


            H_l = 1/sqrt(1 + gama*(abs(P1-P10)+abs(P3-P11)));
            H_r = 1/sqrt(1 + gama*(abs(P1-P15)+abs(P3-P14)));
            V_u = 1/sqrt(1 + gama*(abs(P2-P9)+abs(P4-P16)));
            V_l = 1/sqrt(1 + gama*(abs(P2-P12)+abs(P4-P13)));
            U_45 = 1/sqrt(1 + gama*(abs(P1-P16)+abs(P4-P15)));
            U_135 = 1/sqrt(1 + gama*(abs(P1-P9)+abs(P2-P10)));
            L_45 = 1/sqrt(1 + gama*(abs(P2-P11)+abs(P3-P12)));
            L_135 = 1/sqrt(1 + gama*(abs(P3-P13)+abs(P4-P14)));

            w_hl = H_l * (1 - b_);
            w_hr = H_r * b_;
            w_vu = V_u * (1 - a_);
            w_vl = V_l * a_;
            w_u135 = U_135 * (sqrt(2) - s_) * k_Euclid;
            w_l135 = L_135 * (s_) * k_Euclid;
            w_l45 = L_45 * t_ * k_Euclid;
            w_u45 = U_45 * (sqrt(2) - t_) * k_Euclid;

            D = w_hl + w_hr + w_vu + w_vl + w_u45 + w_u135 + w_l45 + w_l135;

            pred = round((w_hl * P2 + w_hr * P4 + w_vu * P1 + w_vl * P3 + w_u45 * P8 + w_u135 * P5 + w_l45 * P6 + w_l135 * P7)/D);
                  
            inf_matrix(k, 1) = i;
            inf_matrix(k, 2) = j;
            inf_matrix(k, 3) = to_be_processed_img(i, j);
            inf_matrix(k, 4) = pred;
            inf_matrix(k, 5) = abs(P10 - P5) + abs(P5 - P1) + abs(P1 - P8) + abs(P8 - P15) + abs(P11 - P6) + abs(P6 - P3) + abs(P3 - P7) + abs(P7 - P14) + abs(P9 - P5) + abs(P5 - P2) + abs(P2 - P6) + abs(P6 - P12) + abs(P16 - P8) + abs(P8 - P4) + abs(P4 - P7) + abs(P7 - P12)...
                + abs(P9 - P10) + abs(P16 - P1) + abs(P1 - P2) + abs(P2 - P11) + abs(P15 - P4) + abs(P4 - P3) + abs(P3 - P12) + abs(P14 - P13) + abs(P16 - P15) + abs(P9 - P1) + abs(P1 - P4) + abs(P4 - P14) + abs(P10 - P2) + abs(P2 - P3) + abs(P3 - P13) + abs(P11 - P12);
            %构造特征集合
            MeV=mean([P1,P2,P3,P4,P5,P6,P7,P8]);
            GMea=mean([P1,P2,P3,P4,P5,P6,P7,P8,P9,P10,P11,P12,P13,P14,P15,P16]);
            %pixel_Std=std([P1,P2,P3,P4,P5,P6,P7,P8,P9,P10,P11,P12,P13,P14,P15,P16]);
            % F(k,:)=[P1,P2,P3,P4,P5,P6,P7,P8,P9,P10,P11,P12,P13,P14,P15,P16,MeV,GMea,pixel_Std];
            % %kumpulan fitur yang dibangun
            F(k,:)=[P1,P2,P3,P4,P5,P6,P7,P8,P9,P10,P11,P12,P13,P14,P15,P16,MeV,GMea]; %sama
            % F(k,:)=[P1,P2,P3,P4,P5,P6,P7,P8,P9,P10,P11,P12,P13,P14,P15,P16,MeV,GMea,
            % i,j,inf_matrix(k, 5)]; %sama

        end
    end
end

inf_matrix = inf_matrix(1 : k, :);  
F = F(1 : k, :);  