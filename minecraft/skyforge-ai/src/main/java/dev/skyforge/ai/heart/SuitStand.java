package dev.skyforge.ai.heart;

import com.mojang.serialization.MapCodec;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.deploy.NovaSeedItem;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitArmorItem;
import dev.skyforge.suit.SuitHelper;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.component.DataComponents;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.ItemInteractionResult;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.context.BlockPlaceContext;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.BaseEntityBlock;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Mirror;
import net.minecraft.world.level.block.RenderShape;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.level.block.state.properties.BooleanProperty;
import net.minecraft.world.level.block.state.properties.DirectionProperty;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.VoxelShape;

/** A plinth to show a suit on. The suit standing there is the real one (a ParkedSuit), so it can be worn, called and sent to fight like any other. */
public class SuitStand extends BaseEntityBlock {
   private static final MapCodec<SuitStand> CODEC = simpleCodec(SuitStand::new);
   public static final DirectionProperty FACING = BlockStateProperties.HORIZONTAL_FACING;
   public static final BooleanProperty TURN = BooleanProperty.create("turn");
   private static final VoxelShape SHAPE = box(0, 0, 0, 16, 4, 16);

   public SuitStand(Properties props) {
      super(props);
      registerDefaultState(stateDefinition.any().setValue(FACING, Direction.SOUTH).setValue(TURN, false));
   }

   @Override
   protected MapCodec<SuitStand> codec() {
      return CODEC;
   }

   @Override
   protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> b) {
      b.add(FACING, TURN);
   }

   @Override
   public BlockState getStateForPlacement(BlockPlaceContext c) {
      return defaultBlockState().setValue(FACING, c.getHorizontalDirection().getOpposite());
   }

   @Override
   protected BlockState rotate(BlockState s, Rotation r) {
      return s.setValue(FACING, r.rotate(s.getValue(FACING)));
   }

   @Override
   protected BlockState mirror(BlockState s, Mirror m) {
      return s.rotate(m.getRotation(s.getValue(FACING)));
   }

   @Override
   protected RenderShape getRenderShape(BlockState state) {
      return RenderShape.MODEL;
   }

   @Override
   protected VoxelShape getShape(BlockState s, BlockGetter l, BlockPos p, CollisionContext c) {
      return SHAPE;
   }

   /** Who stood on which stand, and when last. Only someone who comes from elsewhere is helped out of their suit. */
   private static final java.util.Map<Player, long[]> STOOD = new java.util.WeakHashMap<>();

   /** Step on it in a suit and the suit stays here. */
   @Override
   public void stepOn(Level level, BlockPos pos, BlockState state, net.minecraft.world.entity.Entity who) {
      super.stepOn(level, pos, state, who);
      if (!(who instanceof ServerPlayer p) || !(level instanceof ServerLevel in)) {
         return;
      }
      long[] was = STOOD.put(p, new long[]{pos.asLong(), level.getGameTime()});
      if (was != null && was[0] == pos.asLong() && level.getGameTime() - was[1] < 12 || p.isShiftKeyDown() || p.isSpectator() || SuitHelper.active(p) == null || Jets.only(p) || Remote.on(p) || Calls.busy(p)) {
         return;
      }
      if (on(level, pos) != null || Party.expected(in, pos)) {
         PowerSystem.message(p, "This stand is taken");
      } else {
         Calls.takeOff(p, home(level, pos));
      }
   }

   @Override
   public BlockEntity newBlockEntity(BlockPos pos, BlockState state) {
      return new Plate(pos, state);
   }

   /** Only there so that the name and the light can be drawn. It keeps nothing. */
   public static class Plate extends BlockEntity {
      /** For the picture: who stands here, looked up now and then. */
      public ParkedSuit seen;
      public long looked;

      public Plate(BlockPos pos, BlockState state) {
         super(dev.skyforge.ai.gear.Gear.STAND_ENTITY.get(), pos, state);
      }
   }

   public static ParkedSuit on(Level level, BlockPos pos) {
      List<ParkedSuit> there = level.getEntitiesOfClass(ParkedSuit.class, new AABB(pos).inflate(-0.2, 0, -0.2).expandTowards(0, 0.6, 0),
         s -> s.ghost == 0 && s.suit() != null && s.blockPosition().equals(pos));
      return there.isEmpty() ? null : there.get(0);
   }

   static Party.Home home(Level level, BlockPos pos) {
      return new Party.Home(level.dimension().location(), new Vec3(pos.getX() + 0.5, pos.getY() + 0.25, pos.getZ() + 0.5), level.getBlockState(pos).getValue(FACING).toYRot(), false);
   }

   @Override
   protected ItemInteractionResult useItemOn(ItemStack held, BlockState state, Level level, BlockPos pos, Player who, InteractionHand hand, BlockHitResult hit) {
      boolean seed = held.getItem() instanceof NovaSeedItem && !NovaSeedItem.contents(held).isEmpty(), piece = held.getItem() instanceof SuitArmorItem;
      if (who.isShiftKeyDown() || !seed && !piece) {
         return ItemInteractionResult.PASS_TO_DEFAULT_BLOCK_INTERACTION;
      }
      if (who instanceof ServerPlayer p && level instanceof ServerLevel in) {
         ParkedSuit s = on(level, pos);
         if (s == null && Party.expected(in, pos)) {
            PowerSystem.message(p, "A suit is already on its way here");
         } else if (s != null && (seed || s.busy || !p.getUUID().equals(s.owner()))) {
            PowerSystem.message(p, seed ? "This stand is taken" : "Not that one");
         } else {
            put(p, in, pos, s, held, seed);
         }
      }
      return ItemInteractionResult.sidedSuccess(level.isClientSide);
   }

   private static void put(ServerPlayer p, ServerLevel level, BlockPos pos, ParkedSuit s, ItemStack held, boolean seed) {
      List<ItemStack> pieces = seed ? NovaSeedItem.contents(held).stream().map(ItemStack::copy).toList() : List.of(held.copyWithCount(1));
      Suit kind = ((SuitArmorItem)pieces.get(0).getItem()).suit;
      if (s != null && s.suit() != kind) {
         PowerSystem.message(p, "That belongs to another suit than the " + s.suit().displayName);
         return;
      }
      ParkedSuit to = s;
      if (to == null) {
         Party.Home at = home(level, pos);
         to = ParkedSuit.make(p, at.at(), at.yaw());
      }
      for (ItemStack i : pieces) {
         EquipmentSlot slot = ((SuitArmorItem)i.getItem()).getEquipmentSlot();
         if (!to.getItemBySlot(slot).isEmpty()) {
            PowerSystem.message(p, "That piece is already on the stand");
            return;
         }
         to.setItemSlot(slot, i);
      }
      if (s == null && !level.addFreshEntity(to)) {
         return;
      }
      if (seed) {                                                 // the reactor stays in the hand, empty, ready to take the suit back
         held.remove(DataComponents.CONTAINER);
      } else {
         held.shrink(1);                                          // also in creative: there is only one of it
      }
      Calls.remember(to);
      PowerSystem.sound(p, seed ? ModContent.NANO.get() : ModContent.SERVO.get(), 0.9F, 1);
      int n = (int)java.util.Arrays.stream(SuitHelper.ARMOR).filter(k -> SuitHelper.worn(p, k) == kind).count();
      PowerSystem.message(p, kind.displayName + " is on show" + (n > 0 ? ". You still wear " + n + " of its pieces" : ""));
   }

   @Override
   protected InteractionResult useWithoutItem(BlockState state, Level level, BlockPos pos, Player who, BlockHitResult hit) {
      if (!(who instanceof ServerPlayer p) || !(level instanceof ServerLevel in)) {
         return InteractionResult.sidedSuccess(level.isClientSide);
      }
      if (p.isShiftKeyDown()) {
         level.setBlockAndUpdate(pos, state.cycle(TURN));
         PowerSystem.message(p, state.getValue(TURN) ? "The suit stands still" : "The suit turns slowly");
         return InteractionResult.CONSUME;
      }
      ParkedSuit s = on(level, pos);
      if (s != null) {
         if (!s.busy && p.getUUID().equals(s.owner())) {
            Calls.board(p, s);
         } else if (!s.busy) {
            PowerSystem.message(p, "This suit answers to someone else");
         }
      } else if (Party.expected(in, pos)) {
         PowerSystem.message(p, "A suit is already on its way here");
      } else if (SuitHelper.active(p) != null && !Jets.only(p)) {
         if (PowerSystem.data(p).flying || !p.onGround()) {
            PowerSystem.message(p, "Land first");
         } else {
            Calls.takeOff(p, home(level, pos));
         }
      } else if (Party.fill(p, List.of(pos)) == 0) {
         PowerSystem.message(p, "No suit is free. Wear one and right-click the stand, or hold a suit piece or a full reactor");
      } else {
         PowerSystem.message(p, "A suit is on its way to the stand");
      }
      return InteractionResult.CONSUME;
   }
}
