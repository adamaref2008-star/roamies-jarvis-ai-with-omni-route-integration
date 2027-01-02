package dev.skyforge.ai.heart;

import dev.skyforge.power.PowerSystem;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.advancements.AdvancementHolder;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.player.Player;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;

/** How many suits someone has made, by printing, building or assembling them. Ten of them open the House Party Protocol. */
public final class Made {
   public static final int PARTY = 10;
   private static final String KEY = "skyforge_made";

   private Made() {
   }

   static void listen() {
      NeoForge.EVENT_BUS.addListener((PlayerEvent.PlayerLoggedInEvent e) -> {
         if (e.getEntity() instanceof ServerPlayer p) {
            if (!kept(p).contains(KEY)) {                 // from before anyone counted: the suits they already own stand for the ones they made
               set(p, Calls.spots(p).size() + PowerSystem.data(p).hangar.size() + (SuitHelper.active(p) == null ? 0 : 1));
            }
            award(p);
         }
      });
   }

   private static CompoundTag kept(ServerPlayer p) {
      return p.getPersistentData().getCompound(Player.PERSISTED_NBT_TAG);
   }

   private static void set(ServerPlayer p, int n) {
      CompoundTag k = kept(p);
      k.putInt(KEY, n);
      p.getPersistentData().put(Player.PERSISTED_NBT_TAG, k);
   }

   public static int count(ServerPlayer p) {
      return kept(p).getInt(KEY);
   }

   public static void add(ServerPlayer p) {
      int n = count(p) + 1;
      set(p, n);
      award(p);
      if (n == PARTY) {
         p.sendSystemMessage(net.minecraft.network.chat.Component.literal("Ten suits made. The House Party Protocol is open: wear a Legion Core and press its key"));
      }
   }

   private static void award(ServerPlayer p) {
      int n = count(p);
      for (String id : new String[]{"first_suit", "ten_suits"}) {
         AdvancementHolder a = p.server.getAdvancements().get(ResourceLocation.fromNamespaceAndPath("skyforge", id));
         for (int i = 1; a != null && i <= Math.min(n, PARTY); i++) {
            if (a.value().criteria().containsKey("made_" + i)) {
               p.getAdvancements().award(a, "made_" + i);
            }
         }
      }
   }
}
