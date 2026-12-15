%optimasi parameter (n*, t*)

function [BN,BTP,BACC]=Select_Calculate_predicted(resorted_pre_sorted_inf_matrix,F,LL,Serit_L)

[row,col]=size(resorted_pre_sorted_inf_matrix);

odd=1:2:row; even=2:2:row;
[FERR,FCP_M,FNum_ER,k,NC]=predit_DC(resorted_pre_sorted_inf_matrix(odd,:),LL,F(odd,:));
[BERR,BCP_M,BNum_ER,k,NC]=predit_DC(resorted_pre_sorted_inf_matrix(even,:),LL,F(even,:));


Num_ACC=zeros(1,10*10); %Storing prediction errors
Num_CL=zeros(1,10*10); %
BACC=-inf;

for j3=1:k
    FsubER=FERR(1:FNum_ER(j3),j3);
    FsubCP=FCP_M(1:FNum_ER(j3),j3);

    BsubER=BERR(1:BNum_ER(j3),j3);
    BsubCP=BCP_M(1:BNum_ER(j3),j3);

    [~,FCP_ID]=sort(FsubCP,'ascend');
    FsubER=FsubER(FCP_ID);

    [~,BCP_ID]=sort(BsubCP,'ascend');
    BsubER=BsubER(BCP_ID);

    [FVAl,FEID]=find(-1<FsubER & FsubER<2);
    [BVAl,BEID]=find(-1<BsubER & BsubER<2);

    CL=min(length(FVAl), length(BVAl));


    Num_CL(1,j3)=CL;
  
    if CL>Serit_L 
        FSLL=FVAl(Serit_L);
        BSLL=BVAl(Serit_L);
        ACC=(Serit_L*2)/(FSLL+BSLL);
       
        Num_ACC(1,j3)=ACC;
        if ACC>BACC
            BACC=ACC;
            BN=NC(1,j3);
            BTP=NC(2,j3);

        end
        
    end

end
[RID,CId]=max(Num_CL);
if BACC==-inf

    BN=NC(1,CId);
    BTP=NC(2,CId);

end

