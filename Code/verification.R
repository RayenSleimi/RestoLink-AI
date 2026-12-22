# Contrôle indépendant avec R de base, sans extension.
# Exécuter après analyse.py, avec Rscript Code/verification.R ou depuis RStudio.
param <- grep("^--file=", commandArgs(FALSE), value=TRUE)
racine <- if (length(param)) dirname(dirname(normalizePath(sub("^--file=", "", param[1])))) else if (dir.exists("Donnees")) "." else ".."
res <- file.path(racine,"Donnees","Resultats")
if (!file.exists(file.path(res, "activite.csv"))) stop("Exécuter d’abord python Code/analyse.py depuis RestoLink.")
lire <- function(nom) {
  lignes <- readLines(file.path(res, paste0(nom, ".csv")), encoding="UTF-8")
  lignes[1] <- sub("^\ufeff", "", lignes[1])
  read.csv(text=lignes, sep=";", dec=".", stringsAsFactors=FALSE)
}
act <- lire("activite")
p <- lire("previsions")
stopifnot(nrow(act)==2190, length(unique(substr(act$date,1,7)))==24)
oct <- subset(act, substr(date,1,7)=="2026-10")
ari <- subset(oct, restaurant_id=="R02")
stopifnot(round(sum(oct$ca),2)==133797.16, sum(oct$terminees)==4211,
          sum(ari$satisfaits)==116, sum(ari$reponses)==290)
test <- subset(p, groupe=="Test")
futur <- subset(p, groupe=="Futur")
stopifnot(nrow(test)==168, nrow(futur)==21, all(is.na(futur$reel)))
# Recalculer J-7 à partir des ventes, sans importer les mesures Power BI.
cle <- paste(act$restaurant_id,act$date)
j7 <- act$ca[match(paste(test$restaurant_id,as.Date(test$date)-7),cle)]
stopifnot(!anyNA(j7), max(abs(j7-test$reference)) < 0.001)
erreur <- abs(test$reel-test$prevision)
bilan <- c(CA_octobre=sum(oct$ca), CSAT_Ariana_pct=100*sum(ari$satisfaits)/sum(ari$reponses),
           MAE_modele=mean(erreur), MAE_J7=mean(abs(test$reel-j7)),
           WAPE_pct=100*sum(erreur)/sum(test$reel), CA_7_jours=sum(futur$prevision))
print(round(bilan,2))
cat("Plus petite erreur sur le test :", if(bilan["MAE_J7"]<bilan["MAE_modele"]) "J-7" else "modele", "\n")
