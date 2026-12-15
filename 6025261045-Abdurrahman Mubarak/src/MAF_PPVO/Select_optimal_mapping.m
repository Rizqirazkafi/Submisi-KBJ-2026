function [Best_Map_ID,Best_Map_CD]=Select_optimal_mapping(Fron_ERR,Back_ERR,EC_List,ED_List)

Map_N=length(EC_List);

Fron_Band=Fron_ERR((-3<Fron_ERR)&(Fron_ERR<2));%((-2<Fron_ERR)&(Fron_ERR<3))
Back_Band=Back_ERR((-3<Back_ERR)&(Back_ERR<2));
MapVery_EC=zeros(Map_N,1);%每个映射的嵌入容量
MapVery_DD=zeros(Map_N,1);
MapVery_UC=zeros(Map_N,1);%每个映射的失真
MapVery_ED=zeros(Map_N,1);%每个映射的单位嵌入容量失真
% if mod(length(Band),2)==1
%     Band=Band(1:end-1); %长度必须是偶数
% end
LPE=min(length(Fron_Band),length(Back_Band));
for n=1:Map_N  %1:Map_N [13 18 19 20]
    EC=EC_List{n};
    ED=ED_List{n};
    

    % set1 = Band(1:2:end); % 奇数索引的元素
    % set2 = Band(2:2:end); % 偶数索引的元素
    set1 = Fron_Band(1:LPE); % 奇数索引的元素
    set2 = Back_Band(1:LPE); % 偶数索引的元素
    pairs = [set1, set2];
    pairs=abs(pairs+0.5); 
    H=zeros(2,2);Shift=0;pair_L=length(set1);
    for i=1:pair_L
        if pairs(i,1) == 0.5 && pairs(i,2) == 0.5
           H(1,1)=H(1,1)+1;
        elseif pairs(i,1) == 0.5 && pairs(i,2) == 1.5
            H(1,2)=H(1,2)+1;
        elseif pairs(i,1) == 1.5 && pairs(i,2) == 0.5
            H(2,1)=H(2,1)+1;
        elseif pairs(i,1) == 1.5 && pairs(i,2) == 1.5
            H(2,2)=H(2,2)+1;
        % elseif (pairs(i,1) == 0.5 && pairs(i,2) >= 1.5) || (pairs(i,1)>= 1.5 && pairs(i,2) == 0.5)
        %     H1=H1+1;
        elseif pairs(i,1) >1.5 || pairs(i,2) > 1.5
            Shift=Shift+1;
        end
    end
        C=sum(sum(EC.*H));
        UC=sum(sum(EC.*H))/sum(H(:));
        D=sum(sum(ED.*H))+Shift*2;
%         D=(sum(sum(Unit_DC.*H))+H1*1.5+Shift*2)/(sum(H(:)+H1+Shift));
        MapVery_EC(n)=C;%每个映射的嵌入容量
        MapVery_DD(n)=D;%每个映射的嵌入容量
        MapVery_UC(n)=UC;%每个映射的失真
        MapVery_ED(n)=D/C;%每个映射的单位嵌入容量失真
end
% [Val,ID]=sort(MapVery_ED,"ascend");
% Tm_MapVery_EC=MapVery_EC(ID);
% [Map_ID,~]=find(Tm_MapVery_EC>messLen);
[CVal,CID]=sort(MapVery_UC,'descend');
TemID=CID(CVal==CVal(1));
TemDC=MapVery_ED(TemID);
[Val,IID]=sort(TemDC,'ascend');
ID=TemID(IID(1));
if isempty(ID)
   Best_Map_ID=19; %最优映射的位置 
else
    Best_Map_ID=ID; %最优映射的位置
end
% Best_Map_ID=ID(Map_ID(1)); %最优映射的位置

Best_Map_CD=Val(1);  %最优映射的失真
end