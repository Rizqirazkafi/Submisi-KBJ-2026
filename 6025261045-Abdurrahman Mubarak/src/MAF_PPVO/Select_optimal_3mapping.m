function [Best_Map_ID,Best_Map_CD]=Select_optimal_3mapping(Fron_ERR,Back_ERR,EC_List,ED_List,messLen)

% [pair_L,B]=size(Pair_Err);
Map_N=length(EC_List);

Fron_Band=Fron_ERR((-4<Fron_ERR)&(Fron_ERR<3));%((-2<Fron_ERR)&(Fron_ERR<3))
Back_Band=Back_ERR((-4<Back_ERR)&(Back_ERR<3));
MapVery_EC=zeros(Map_N,1);%The embedding capacity of each mapping
MapVery_UC=zeros(Map_N,1);%Distortion of each mapping
MapVery_ED=zeros(Map_N,1);%Distortion of embedding capacity 
% for each mapped unit

LPE=min(length(Fron_Band),length(Back_Band));

for n=1:Map_N
    C=0;
    D=0;
    EC=EC_List{n};
    ED=ED_List{n};
    

    set1 = Fron_Band(1:LPE); % Elements at odd indices
    set2 = Back_Band(1:LPE); % Elements at even indices
    pairs = [set1, set2];
    pairs=abs(pairs+0.5); %-0.5
    H=zeros(3,3);Shift=0;
    MapVery_UC(n,1)=length(find(EC>0));
    pair_L=length(set1);
    for i=1:pair_L

        if pairs(i,1) == 0.5 && pairs(i,2) == 0.5 %1
           H(1,1)=H(1,1)+1;
           C=C+EC(1,1);
           D=D+ED(1,1);
        elseif pairs(i,1) == 0.5 && pairs(i,2) == 1.5 %2
            H(1,2)=H(1,2)+1;
            C=C+EC(1,2);
            D=D+ED(1,2);
        elseif pairs(i,1) == 0.5 && pairs(i,2) == 2.5 %5
            H(1,3)=H(1,3)+1;
            C=C+EC(1,3);
            D=D+ED(1,3);
        elseif pairs(i,1) == 1.5 && pairs(i,2) == 0.5 %3
            H(2,1)=H(2,1)+1;
            C=C+EC(2,1);
            D=D+ED(2,1);
        elseif pairs(i,1) == 2.5 && pairs(i,2) == 0.5 %6
            H(3,1)=H(3,1)+1;
            C=C+EC(3,1);
            D=D+ED(3,1);
        elseif pairs(i,1) == 1.5 && pairs(i,2) == 1.5 %4
            H(2,2)=H(2,2)+1;
            C=C+EC(2,2);
            D=D+ED(2,2);
        elseif pairs(i,1) == 1.5 && pairs(i,2) == 2.5 %7
            H(2,3)=H(2,3)+1;
            C=C+EC(2,3);
            D=D+ED(2,3);
        elseif pairs(i,1) == 2.5 && pairs(i,2) == 1.5 %8
            H(3,2)=H(3,2)+1;
            C=C+EC(3,2);
            D=D+ED(3,2);
        elseif pairs(i,1) == 2.5 && pairs(i,2) == 2.5 %9
            H(3,3)=H(3,3)+1;
            C=C+EC(3,3);
            D=D+ED(3,3);
        % elseif (pairs(i,1) == 0.5 && pairs(i,2) >= 1.5) || (pairs(i,1)>= 1.5 && pairs(i,2) == 0.5)
        %     H1=H1+1;
        elseif pairs(i,1) >2.5 || pairs(i,2) > 2.5
            Shift=Shift+1;
        end
        if C>messLen
            break
        end
    end

        MapVery_EC(n)=C;%The embedding capacity of each mapping
      
        MapVery_ED(n)=D/C;%Distortion of embedding capacity for each mapped unit
       
end

[CVal,CID]=sort(MapVery_UC,'descend');
TemID=CID(CVal==CVal(1));
TemDC=MapVery_ED(TemID);
[Val,IID]=sort(TemDC,'ascend');
ID=TemID(IID(1));

Tm_MapVery_EC=MapVery_EC(ID);
% [Map_ID,~]=find(Tm_MapVery_EC>messLen);
if isempty(ID) & Tm_MapVery_EC>messLen
% if isempty(Map_ID)
   Best_Map_ID=231; %The best mapping location  % The optimal for 9 peak points is 459 TemID 227
else
    Best_Map_ID=ID; %The best mapping location

end

Best_Map_CD=MapVery_ED(Best_Map_ID);  %Distortion of the optimal mapping
end