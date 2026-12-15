function [Pre_V,ERR,ID_OP,CP_ID]=Calculate_predicted_and_select_optimal_mapping(inf_matrix_S,F,LL,Nu)
%输入：inf_matrix_level1  ，总共5列，1-2列位置，3列原始像素值，4列预测值，5复杂度值 % 复杂度值在第5列
%F  特征矩阵
%LL，Nu 局部 使用长度，和选择相似像素数目Nu计算预测值
inf_matrix=[inf_matrix_S F];% 合并特征集合，为了跟着排序

%根据预测值和复杂度值进行排序
[L, ~] = size(inf_matrix);
pre_sorted_inf_matrix = sortrows(inf_matrix, 4);
resorted_pre_sorted_inf_matrix = pre_sorted_inf_matrix; %第一次排序
mark = 1;
d = 1;
for i = 2 : L
    if pre_sorted_inf_matrix(i, 4) ~= pre_sorted_inf_matrix(i - 1, 4)
        if d == 1
            direction = 'ascend';
        else
            direction = 'descend';
        end
        resorted_pre_sorted_inf_matrix(mark : i - 1, :) = sortrows(pre_sorted_inf_matrix(mark : i - 1, :), 5, direction); 
        mark = i;
        d = d * (-1);
    end
end

% resorted_pre_sorted_inf_matrix_inverse = resorted_pre_sorted_inf_matrix(end : -1 : 1, :);
%根据预测值和复杂度值进行排序
FF=resorted_pre_sorted_inf_matrix(:,6:end);%特征集合
ID_OP=zeros(L-Nu,2);%位置
Pre_V=zeros(L-Nu,1); %存放预测值
ERR=zeros(L-Nu,1); %存放预测误差
CP_M=zeros(L-Nu,1); %真实的嵌入使用位置
k=0;
for i=1:L-Nu
    if (L-i)<LL
          TeA=resorted_pre_sorted_inf_matrix(i+1:end,3);
          CPA=resorted_pre_sorted_inf_matrix(i+1:end,5);%复杂度值
          TeFA=FF(i+1:end,:);
          TeFB=FF(i,:);
          LTeFB=ones(size(TeFA,1),1)*TeFB;
    else
          TeA=resorted_pre_sorted_inf_matrix(i+1:i+LL,3);
          CPA=resorted_pre_sorted_inf_matrix(i+1:i+LL,5);%复杂度值
          TeFA=FF(i+1:i+LL,:);
          TeFB=FF(i,:);
          LTeFB=ones(LL,1)*TeFB;
    end
     
    Dif= (sum((LTeFB-TeFA).^2,2)).^(1/2);
    [~,ID]=sort(Dif,'ascend');
    Pre_V(i)=round(sum(TeA(ID(1:Nu)))/Nu); %计算预测值
    ERR(i)=resorted_pre_sorted_inf_matrix(i,3)-Pre_V(i);
    ID_OP(i,:)=resorted_pre_sorted_inf_matrix(i,1:2);
    CP_M(i) = mean([CPA(ID(1:Nu));resorted_pre_sorted_inf_matrix(i,5)]);%平均复杂度值，需要确定像素使用的优先级
    k=k+1;
    % CP_M(i) = resorted_pre_sorted_inf_matrix(i,5);%平均复杂度值
end
Pre_V=Pre_V(1:k);
ERR=ERR(1:k);
CP_M=CP_M(1:k);
ID_OP=ID_OP(1:k,:);
% Sig_flag=Sig_flag(1:k-1,:);
%像素复杂度值排序
% CP=resorted_pre_sorted_inf_matrix(:,5);
[~,CP_ID]=sort(CP_M,'ascend');
ERR=ERR(CP_ID);
ID_OP=ID_OP(CP_ID,:);
% Sig_flag=Sig_flag(CP_ID,:);




