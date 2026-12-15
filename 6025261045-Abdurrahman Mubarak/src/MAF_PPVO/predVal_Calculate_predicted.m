function [Pre_V,ERR,ID_OP,CP_ID,Sig_flag]=predVal_Calculate_predicted(inf_matrix_S,F,LL,Nu)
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
% ID_OP=resorted_pre_sorted_inf_matrix(1:end-Nu,1:5);
ID_OP=zeros(L-Nu,2); %存放位置
Pre_V=zeros(L-Nu,1); %存放预测值
ERR=zeros(L-Nu,1); %存放预测误差
CP_M=zeros(L-Nu,1); %真实的嵌入使用位置
Sig_flag=zeros(L-Nu,1); %像素修改符合

k=1;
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
     
    % Dif= (sum((LTeFB-TeFA).^2,2)).^(1/2);
    % [~,ID]=sort(Dif,'ascend');
    DAA=abs(ones(LL,1)*resorted_pre_sorted_inf_matrix(i,4)-TeA);
    [TaVal,TaID]=sort(DAA,'ascend');

    TTeA=TeA(TaID(1:Nu));
    CPA=CPA(TaID(1:Nu));
    CPmax=max(resorted_pre_sorted_inf_matrix(:,5));
    CPmin=min(resorted_pre_sorted_inf_matrix(:,5));
 %    SS=[7*2:10:Nu]; %Mv,K
 %    %根据复杂度分级确定 上下文数目
 %    % SCP=linspace(CPmin, CPmax, length(SS)+1);
    TT=[2 6 12];
    if resorted_pre_sorted_inf_matrix(i,5)==CPmax
        CP_level=length(TT);
    else
        CP_level=floor((resorted_pre_sorted_inf_matrix(i,5)-CPmin)/(CPmax-CPmin)*length(TT))+1;
    end
 %    OCn=SS(CP_level);
 % %根据复杂度分级确定 上下文数目

    %根据复杂度分级确定 上下文数目
    % %选择上下文的数目
    % T=25;CPTeam=inf;
    % for cn=14:4:40
    %     context=TTeA(1:cn);
    %     % TCPA=CPA(1:cn);
    %     % B = mean(TCPA);
    %     % SCC=sum(abs(ones(cn,1)*resorted_pre_sorted_inf_matrix(i,4)-context))/cn;
    %     % B=sum(abs(ones(cn,1)*resorted_pre_sorted_inf_matrix(i,4)-context))/cn;
    %     % SCC = calcSCC(context);%计算序列平均差值绝对值，选择上下文的数目
    %     BB1 = calcSCC(context);%计算序列平均差值绝对值，选择上下文的数目
    %     % Cmax=max(context);
    %     % Cmin=min(context);
    %     % B=(Cmax-Cmin)/cn;
    %     [Vcontext,CCID]=sort(context,'ascend');
    %      Pmax=round(mean(Vcontext(end-6:end))); %end-6:end
    %      Pmin=round(mean(Vcontext(1:7)));%1:7
    %      BB2=(Pmax-Pmin); %/cn  +abs((resorted_pre_sorted_inf_matrix(i,4)-mean(context)))
    %      Dmax=abs(Pmax-resorted_pre_sorted_inf_matrix(i,4));
    %      Dmin=abs(Pmin-resorted_pre_sorted_inf_matrix(i,4));
    %      BB3=min(Dmax,Dmin);
    %      B=BB1+BB2+BB3;
    %     % if SCC<=T
    %     %     break
    %     % end
    %     if B<CPTeam
    %         CPTeam=B;
    %         OCn=cn;
    %     end
    % end
    OCn=2*6+TT(CP_level);
    CTeA=TTeA(1:OCn);%上下文
    %Nu=OCn;
    %选择上下文的数目

    % CTeA=TTeA;%上下文

    %计算最大最小值
    [TeaVal,TeaID]=sort(CTeA,'ascend');
    % Cmax=TeaVal(end);
    % Cmin=TeaVal(1);
    % DAmax=(Cmax-TeaVal(end-1))+(TeaVal(end-1)-TeaVal(end-2));
    % DAmin=(TeaVal(2)-Cmin)+(TeaVal(3)-TeaVal(2));
    % PTmax1=0;PTmax2=1;

    % if DAmax>PTmax2
    %      Pmax=round(mean(TeaVal(end-2:end)));
    % elseif DAmax>PTmax1
    %     Pmax=round(mean(TeaVal(end-1:end)));
    % elseif DAmax<=PTmax1
    %      Pmax=TeaVal(end);
    % end
    % 
    % if DAmin>PTmax2
    %      Pmin=round(mean(TeaVal(1:3)));
    % elseif DAmin>PTmax1
    %     Pmin=round(mean(TeaVal(1:2)));
    % elseif DAmin<=PTmax1
    %      Pmin=TeaVal(1);
    % end

     % Pmax=round(mean(TeaVal(end-2:end)));
     % Pmin=round(mean(TeaVal(1:3)));
     Pmax=round(mean(TeaVal(end-5:end))); %end-6:end
     Pmin=round(mean(TeaVal(1:6)));%1:7
    % Pmax=max(TTeA);
    % Pmin=min(TTeA);
    if Pmax==Pmin
        Pmin=Pmin-1;
    end
    PP=resorted_pre_sorted_inf_matrix(i,3);%需要计算预测值的像素
    
    if PP>=Pmax
        Pre_V(k)=Pmax;
        ERR(k)=PP-Pre_V(k);
    % CP_M(k) = mean([CPA(ID(1:Nu));resorted_pre_sorted_inf_matrix(i,5)]);%平均复杂度值
    CP_M(k) = mean([CPA(1:OCn);resorted_pre_sorted_inf_matrix(i,5)]);%平均复杂度值
    ID_OP(k,:)=resorted_pre_sorted_inf_matrix(i,1:2);
    Sig_flag(k,:)=1;
    k=k+1;
    elseif PP<=Pmin
        Pre_V(k)=Pmin;
        ERR(k)=Pre_V(k)-PP;
    % CP_M(k) = mean([CPA(ID(1:Nu));resorted_pre_sorted_inf_matrix(i,5)]);%平均复杂度值
     CP_M(k) = mean([CPA(1:OCn);resorted_pre_sorted_inf_matrix(i,5)]);%平均复杂度值
    ID_OP(k,:)=resorted_pre_sorted_inf_matrix(i,1:2);
    Sig_flag(k,:)=-1;
    k=k+1;
    
    % else
    %     Pre_V(i)=round(sum(TeA(ID(1:4)))/4);
    end

    % Pre_V(i)=round(sum(TeA(ID(1:Nu)))/Nu); %计算预测值
    
    % CP_M(i) = resorted_pre_sorted_inf_matrix(i,5);%平均复杂度值
end
Pre_V=Pre_V(1:k-1);
ERR=ERR(1:k-1);
CP_M=CP_M(1:k-1);
ID_OP=ID_OP(1:k-1,:);
Sig_flag=Sig_flag(1:k-1,:);
%像素复杂度值排序
% CP=resorted_pre_sorted_inf_matrix(:,5);
[~,CP_ID]=sort(CP_M,'ascend');
ERR=ERR(CP_ID);
ID_OP=ID_OP(CP_ID,:);
Sig_flag=Sig_flag(CP_ID,:);
% for j = 1:L-Nu
% 
%     % 当前窗口结束位置（防止越界）
%     idx_end = min(j + LL - 1, L);
% 
%     % 只使用原始数据 x
%     CP_M(j) = mean(CP(j:idx_end));
% 
% end
% [~,CP_ID]=sort(CP_M,'ascend');



